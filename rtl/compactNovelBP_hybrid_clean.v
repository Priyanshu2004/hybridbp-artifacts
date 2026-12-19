`timescale 1ns/1ps

module compactNovelBP_hybrid #(
    parameter HISTORY_LEN   = 8,
    parameter NUM_ENTRIES   = 64,
    parameter INDEX_BITS    = 6,
    parameter W_BITS        = 2,
    parameter HIST_LEN_POW  = 4,
    parameter THETA_SCALE_PERCENT = 100,
    // Fixed Mode-B hardware trains every eligible branch; this compile-time
    // specialization removes the unused confidence-threshold path from its
    // weight-update enable. Runtime builds leave this parameter at zero.
    parameter FORCE_TRAIN_EVERY_BRANCH = 0
)(
    input  wire                   clk,
    input  wire                   rst,
    input  wire                   mode,
    input  wire [31:0]            pred_pc,
    output wire                   prediction,
    output wire                   pred_comb_out,
    output wire [INDEX_BITS-1:0]  pred_index_out,
    output wire [HISTORY_LEN-1:0] pred_ghr_comb_out,
    output wire [1:0]             confidence,
    output wire [31:0]            dot_out,
    output wire [31:0]            dot_comb_out,
    output wire [HISTORY_LEN-1:0] ghr_out,
    input  wire                   train_en,
    input  wire [31:0]            train_pc, // retained for trace/debug compatibility
    input  wire [INDEX_BITS-1:0]  train_index,
    input  wire                   train_mode,
    input  wire [HISTORY_LEN-1:0] ghr_at_pred,
    input  wire [31:0]            dot_at_pred,
    input  wire                   actual_taken,
    input  wire                   was_mispredict
);

    generate
        if (HISTORY_LEN <= 0) begin : assert_history_len
            initial $error("compactNovelBP_hybrid: HISTORY_LEN must be > 0 (got %0d)", HISTORY_LEN);
        end
        if (HIST_LEN_POW > HISTORY_LEN) begin : assert_hist_len_pow
            initial $error("compactNovelBP_hybrid: HIST_LEN_POW (%0d) must be <= HISTORY_LEN (%0d)", HIST_LEN_POW, HISTORY_LEN);
        end
        if (HIST_LEN_POW <= 0) begin : assert_hist_len_pow_min
            initial $error("compactNovelBP_hybrid: HIST_LEN_POW must be > 0 (got %0d)", HIST_LEN_POW);
        end
        if (NUM_ENTRIES != (1 << INDEX_BITS)) begin : assert_num_entries
            initial $error("compactNovelBP_hybrid: NUM_ENTRIES (%0d) must equal 2^INDEX_BITS (%0d)", NUM_ENTRIES, (1 << INDEX_BITS));
        end
        if (W_BITS < 2) begin : assert_w_bits
            initial $error("compactNovelBP_hybrid: W_BITS must be >= 2 (got %0d)", W_BITS);
        end
        if (THETA_SCALE_PERCENT < 0 || THETA_SCALE_PERCENT > 200) begin : assert_theta_scale
            initial $error("compactNovelBP_hybrid: THETA_SCALE_PERCENT must be in [0,200]");
        end
        if (FORCE_TRAIN_EVERY_BRANCH != 0 && FORCE_TRAIN_EVERY_BRANCH != 1) begin : assert_force_train
            initial $error("compactNovelBP_hybrid: FORCE_TRAIN_EVERY_BRANCH must be 0 or 1");
        end
    endgenerate

    localparam W_MAX      = (1 << (W_BITS-1)) - 1;
    localparam MAX_DOT_MAG = (HISTORY_LEN + 1) * W_MAX;
    localparam DOT_BITS   = $clog2(MAX_DOT_MAG + 1) + 1;
    localparam THETA_BITS = DOT_BITS + 1;

    reg signed [W_BITS-1:0] wt [0:NUM_ENTRIES-1][0:HISTORY_LEN];
    reg signed [W_BITS-1:0] lb [0:NUM_ENTRIES-1][0:HISTORY_LEN];
    reg [HISTORY_LEN-1:0]   ghr;
    reg [3:0]               conf_cnt [0:NUM_ENTRIES-1];
    reg                     cold     [0:NUM_ENTRIES-1];

    localparam AHL_BITS = $clog2(HISTORY_LEN+1);
    wire [AHL_BITS-1:0] active_hist_len = mode ? HISTORY_LEN[AHL_BITS-1:0]
                                                : HIST_LEN_POW[AHL_BITS-1:0];

    localparam NUM_FOLD_CHUNKS = (HISTORY_LEN + INDEX_BITS - 1) / INDEX_BITS;

    // Parallel short-/long-history prediction cones.  Both candidate indices
    // and dot products are evaluated independently; mode selects only the
    // completed candidate.  This removes the mode signal from the XOR-fold /
    // table-index / dot-product chain feeding the IF1 next-PC decision.
    // Functional selection remains identical to the original single cone.
    function [INDEX_BITS-1:0] fold_history;
        input [HISTORY_LEN-1:0] history_value;
        input [AHL_BITS-1:0] history_length;
        integer ci;
        reg [HISTORY_LEN-1:0] masked_history;
        reg [31:0] tmp;
        reg [INDEX_BITS-1:0] folded;
        begin
            masked_history = history_value &
                ({HISTORY_LEN{1'b1}} >> (HISTORY_LEN-history_length));
            folded = {INDEX_BITS{1'b0}};
            for (ci=0; ci<NUM_FOLD_CHUNKS; ci=ci+1) begin
                tmp = {{(32-HISTORY_LEN){1'b0}}, masked_history} >> (ci*INDEX_BITS);
                folded = folded ^ tmp[INDEX_BITS-1:0];
            end
            fold_history = folded;
        end
    endfunction

    wire [INDEX_BITS-1:0] pidx_short = pred_pc[INDEX_BITS+1:2] ^
                                         fold_history(ghr, HIST_LEN_POW[AHL_BITS-1:0]);
    wire [INDEX_BITS-1:0] pidx_long  = pred_pc[INDEX_BITS+1:2] ^
                                         fold_history(ghr, HISTORY_LEN[AHL_BITS-1:0]);
    wire [INDEX_BITS-1:0] pidx = mode ? pidx_long : pidx_short;
    // Train the exact table entry used for this branch's prediction.  The
    // processor pipelines this index with the instruction; recomputing it
    // from the live mode would mis-train branches that cross a mode transition.
    wire [INDEX_BITS-1:0] tidx = train_index;
    assign pred_index_out = pidx;
    // Export the exact GHR state used by pidx/dot_comb. The processor captures
    // it into IF2 with the selected index and dot product, so a later pipeline
    // stall cannot substitute a newer GHR when the instruction advances.
    assign pred_ghr_comb_out = ghr;

    // Four-way partial sums reduce the serial adder depth on the prediction
    // path.  Terms are distributed by history position modulo four; the four
    // partial sums are then combined as a balanced 2-level tree.  The signed
    // arithmetic and term membership are identical to the original serial
    // accumulation: Mode A uses bias + HIST_LEN_POW terms, Mode B uses all
    // HISTORY_LEN terms.  This is a datapath reassociation only.
    reg signed [DOT_BITS-1:0] dot_short_g0, dot_short_g1;
    reg signed [DOT_BITS-1:0] dot_short_g2, dot_short_g3;
    reg signed [DOT_BITS-1:0] dot_long_g0,  dot_long_g1;
    reg signed [DOT_BITS-1:0] dot_long_g2,  dot_long_g3;
    reg signed [DOT_BITS-1:0] short_term, long_term;
    integer dk;
    always @(*) begin : dot_products_parallel
        dot_short_g0 = {{(DOT_BITS-W_BITS){lb[pidx_short][0][W_BITS-1]}}, lb[pidx_short][0]};
        dot_short_g1 = {DOT_BITS{1'b0}};
        dot_short_g2 = {DOT_BITS{1'b0}};
        dot_short_g3 = {DOT_BITS{1'b0}};

        dot_long_g0 = {{(DOT_BITS-W_BITS){lb[pidx_long][0][W_BITS-1]}}, lb[pidx_long][0]};
        dot_long_g1 = {DOT_BITS{1'b0}};
        dot_long_g2 = {DOT_BITS{1'b0}};
        dot_long_g3 = {DOT_BITS{1'b0}};

        short_term = {DOT_BITS{1'b0}};
        long_term  = {DOT_BITS{1'b0}};
        for (dk=1; dk<=HISTORY_LEN; dk=dk+1) begin
            short_term = {{(DOT_BITS-W_BITS){lb[pidx_short][dk][W_BITS-1]}}, lb[pidx_short][dk]};
            long_term  = {{(DOT_BITS-W_BITS){lb[pidx_long][dk][W_BITS-1]}}, lb[pidx_long][dk]};

            if (dk <= HIST_LEN_POW) begin
                if (ghr[dk-1]) begin
                    case (dk % 4)
                        0: dot_short_g0 = dot_short_g0 + short_term;
                        1: dot_short_g1 = dot_short_g1 + short_term;
                        2: dot_short_g2 = dot_short_g2 + short_term;
                        3: dot_short_g3 = dot_short_g3 + short_term;
                    endcase
                end else begin
                    case (dk % 4)
                        0: dot_short_g0 = dot_short_g0 - short_term;
                        1: dot_short_g1 = dot_short_g1 - short_term;
                        2: dot_short_g2 = dot_short_g2 - short_term;
                        3: dot_short_g3 = dot_short_g3 - short_term;
                    endcase
                end
            end

            if (ghr[dk-1]) begin
                case (dk % 4)
                    0: dot_long_g0 = dot_long_g0 + long_term;
                    1: dot_long_g1 = dot_long_g1 + long_term;
                    2: dot_long_g2 = dot_long_g2 + long_term;
                    3: dot_long_g3 = dot_long_g3 + long_term;
                endcase
            end else begin
                case (dk % 4)
                    0: dot_long_g0 = dot_long_g0 - long_term;
                    1: dot_long_g1 = dot_long_g1 - long_term;
                    2: dot_long_g2 = dot_long_g2 - long_term;
                    3: dot_long_g3 = dot_long_g3 - long_term;
                endcase
            end
        end
    end

    wire signed [DOT_BITS-1:0] dot_short =
        (dot_short_g0 + dot_short_g1) + (dot_short_g2 + dot_short_g3);
    wire signed [DOT_BITS-1:0] dot_long =
        (dot_long_g0 + dot_long_g1) + (dot_long_g2 + dot_long_g3);
    wire signed [DOT_BITS-1:0] dot_comb = mode ? dot_long : dot_short;

    reg pred_reg;
    reg [31:0]            dot_out_reg;
    reg [HISTORY_LEN-1:0] ghr_out_reg;

    always @(posedge clk or posedge rst) begin
        if (rst) begin
            pred_reg    <= 1'b0;
            dot_out_reg <= 32'b0;
            ghr_out_reg <= {HISTORY_LEN{1'b0}};
        end else begin
            pred_reg    <= (dot_comb >= 0);
            dot_out_reg <= {{(32-DOT_BITS){dot_comb[DOT_BITS-1]}}, dot_comb};
            ghr_out_reg <= ghr;
        end
    end

    assign prediction    = pred_reg;
    assign pred_comb_out = (dot_comb >= 0);
    assign dot_out       = dot_out_reg;
    assign dot_comb_out  = {{(32-DOT_BITS){dot_comb[DOT_BITS-1]}}, dot_comb};
    assign ghr_out       = ghr_out_reg;

    wire signed [DOT_BITS:0] dot_comb_sx = {dot_comb[DOT_BITS-1], dot_comb};
    wire signed [DOT_BITS:0] dot_abs     = dot_comb_sx[DOT_BITS] ? -dot_comb_sx : dot_comb_sx;

    wire [THETA_BITS-1:0] theta_base_eff =
        (active_hist_len * W_MAX * THETA_SCALE_PERCENT) / 200;

    reg [1:0] conf_reg;
    always @(posedge clk or posedge rst) begin
        if (rst)
            conf_reg <= 2'b00;
        else
            conf_reg <= (cold[pidx])                              ? 2'b00 :
                        (dot_abs < $signed({1'b0,theta_base_eff}>>1)) ? 2'b01 :
                        (dot_abs < $signed({1'b0,theta_base_eff}))    ? 2'b10 : 2'b11;
    end
    assign confidence = conf_reg;

    wire signed [32:0] dot_at_pred_sx = {dot_at_pred[31], dot_at_pred};
    wire signed [32:0] dot_abs_train  = dot_at_pred_sx[32] ? -dot_at_pred_sx : dot_at_pred_sx;
    // Power-mode training is only selected in Mode A, whose active history
    // length is HIST_LEN_POW.  Keep this threshold independent of the live
    // prediction mode so the update-enable path is driven by the pipelined
    // train_mode bit rather than by the asynchronous runtime control path.
    localparam [THETA_BITS-1:0] THETA_BASE_POWER =
        (HIST_LEN_POW * W_MAX * THETA_SCALE_PERCENT) / 200;
    wire [THETA_BITS-1:0] theta_eff      = THETA_BASE_POWER + {{(THETA_BITS-2){1'b0}}, conf_cnt[tidx][3:2]};

    // FIX H-2 guard: clamp adaptive_theta to zero to prevent unsigned underflow
    // when theta_eff < conf_cnt bits, which previously wrapped to a large value
    // and forced unconditional training in power mode during warm-up.
    wire [THETA_BITS-1:0] conf_trim      = {{(THETA_BITS-3){1'b0}}, conf_cnt[tidx][2:0]};
    wire [THETA_BITS-1:0] adaptive_theta = (theta_eff >= conf_trim) ? theta_eff - conf_trim
                                                                     : {THETA_BITS{1'b0}};

    wire do_train_power = train_en & (was_mispredict | cold[tidx] |
                                       (dot_abs_train < {{(33-THETA_BITS){1'b0}}, adaptive_theta}));
    wire do_train_speed = train_en;

    // In fixed Mode B, all eligible branches train regardless of confidence.
    // Runtime-selectable builds retain the prediction-time train_mode mux;
    // fixed Mode A retains confidence/misprediction/cold-entry gating.
    wire do_train_dynamic = train_mode ? do_train_speed : do_train_power;
    wire do_train = FORCE_TRAIN_EVERY_BRANCH ? train_en : do_train_dynamic;

    function signed [W_BITS-1:0] sat_inc;
        input signed [W_BITS-1:0] w;
        sat_inc = (w < $signed(W_MAX)) ? w + 1'b1 : w;
    endfunction

    function signed [W_BITS-1:0] sat_dec;
        input signed [W_BITS-1:0] w;
        sat_dec = (w > $signed(-W_MAX)) ? w - 1'b1 : w;
    endfunction

    always @(posedge clk or posedge rst) begin : weight_update
        integer i, j;
        if (rst) begin
            ghr <= 0;
            for (i = 0; i < NUM_ENTRIES; i = i + 1) begin
                conf_cnt[i] <= 4'b0;
                cold[i]     <= 1'b1;
                for (j = 0; j <= HISTORY_LEN; j = j + 1) begin
                    wt[i][j] <= 0;
                    lb[i][j] <= 0;
                end
            end
        end else begin

            for (j = 0; j <= HISTORY_LEN; j = j + 1) begin
                lb[pidx][j] <= wt[pidx][j];
            end

            if (do_train) begin
                if (actual_taken)
                    wt[tidx][0] <= sat_inc(wt[tidx][0]);
                else
                    wt[tidx][0] <= sat_dec(wt[tidx][0]);

                for (i = 1; i <= HISTORY_LEN; i = i + 1) begin
                    if (ghr_at_pred[i-1] == actual_taken)
                        wt[tidx][i] <= sat_inc(wt[tidx][i]);
                    else
                        wt[tidx][i] <= sat_dec(wt[tidx][i]);
                end
                cold[tidx] <= 1'b0;
            end

            if (train_en) begin
                if (was_mispredict)
                    conf_cnt[tidx] <= 4'b0;
                else if (conf_cnt[tidx] < 4'hF)
                    conf_cnt[tidx] <= conf_cnt[tidx] + 4'b1;

                // FIX (defect 2, audit 2026-12-06): GHR is committed-only (updated
                // here at resolution), so restoring from the fetch-time snapshot
                // ghr_at_pred on a mispredict discards every older branch that
                // resolved between this branch's fetch and its resolution. Always
                // shift from the current committed ghr instead.
                ghr <= {ghr[HISTORY_LEN-2:0], actual_taken};
            end
        end
    end

endmodule