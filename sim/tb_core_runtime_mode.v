`timescale 1ns/1ps
// Core-level directed Vivado 2025.2 XSim testbench.
// Checks prediction-time metadata through IF1 -> IF2 -> D -> EX1 -> EX2,
// the registered EX2 -> bp_train_* boundary, and the predictor's subsequent
// training edge. Stimulus is driven on negedge to avoid active-region races.
module tb_core_runtime_mode;
    reg clk = 1'b0;
    reg rst = 1'b1;
    reg mode = 1'b0;
    wire [7:0] led;

    riscv_7stage #(
        .W_BITS(2), .MEM_DEPTH(256), .ENABLE_BTB(1),
        .HISTORY_LEN(8), .NUM_ENTRIES(64), .INDEX_BITS(6),
        .HIST_LEN_POW(4), .BTB_WRITE_POLICY(0),
        .HALT_ON_EBREAK(0), .THETA_SCALE_PERCENT(100),
        .FORCE_TRAIN_EVERY_BRANCH(0)
    ) dut (.clk(clk), .rst(rst), .mode(mode), .led(led));

    always #5 clk = ~clk;

    integer cyc = 0;
    integer errs = 0;
    integer branch_resolutions = 0;
    integer saw_a_to_b = 0;
    integer saw_b_to_a = 0;
    integer saw_mixed_inflight = 0;
    integer saw_mispred_during_switch = 0;
    integer saw_wt_checked = 0;
    integer saw_gated_skip_ab = 0;

    // EX2 metadata is registered by the core at edge T and consumed by u_bp
    // at edge T+1. Capture at T, compare u_bp inputs before its T+1 NBA update.
    reg exp_pend = 1'b0;
    reg [31:0] exp_pc;
    reg [5:0] exp_idx;
    reg exp_mode;
    reg [7:0] exp_ghr;
    reg [31:0] exp_dot;
    reg exp_taken;
    reg exp_mispred;

    // Check state after the predictor's T+1 nonblocking assignments settle.
    reg chk_post_valid = 1'b0;
    reg [5:0] chk_post_idx;
    reg chk_post_do_train;
    integer chk_post_exp_w0;
    reg [7:0] chk_post_exp_ghr;
    reg [7:0] oracle_ghr = 8'h00;
    integer old_w0_i;
    integer got_w0_i;
    reg seen_a;
    reg seen_b;

    always @(posedge clk) begin
        if (rst) begin
            exp_pend       <= 1'b0;
            chk_post_valid <= 1'b0;
            oracle_ghr     <= 8'h00;
        end else begin
            chk_post_valid <= 1'b0;

            // Observe mixed-mode branch occupancy across the live pipeline.
            seen_a = 1'b0;
            seen_b = 1'b0;
            if (dut.if2_valid &&
                ((dut.imem[dut.if2_pc[9:2]] & 32'h0000_007F) == 32'h0000_0063)) begin
                if (dut.if2_mode === 1'b0) seen_a = 1'b1;
                else if (dut.if2_mode === 1'b1) seen_b = 1'b1;
            end
            if (dut.id_valid && dut.id_is_branch) begin
                if (dut.id_mode === 1'b0) seen_a = 1'b1;
                else if (dut.id_mode === 1'b1) seen_b = 1'b1;
            end
            if (dut.ex1_valid && dut.ex1_is_branch) begin
                if (dut.ex1_mode === 1'b0) seen_a = 1'b1;
                else if (dut.ex1_mode === 1'b1) seen_b = 1'b1;
            end
            if (dut.ex2_valid && dut.ex2_is_branch) begin
                if (dut.ex2_mode === 1'b0) seen_a = 1'b1;
                else if (dut.ex2_mode === 1'b1) seen_b = 1'b1;
            end
            if (seen_a && seen_b) saw_mixed_inflight = saw_mixed_inflight + 1;

            // Validate the prior cycle's EX2 branch at the actual predictor input.
            if (exp_pend) begin
                if (dut.u_bp.train_en       !== 1'b1        ||
                    dut.u_bp.train_pc       !== exp_pc      ||
                    dut.u_bp.train_index    !== exp_idx     ||
                    dut.u_bp.train_mode     !== exp_mode    ||
                    dut.u_bp.ghr_at_pred    !== exp_ghr     ||
                    dut.u_bp.dot_at_pred    !== exp_dot     ||
                    dut.u_bp.actual_taken   !== exp_taken   ||
                    dut.u_bp.was_mispredict !== exp_mispred ||
                    dut.u_bp.tidx           !== exp_idx) begin
                    $display("FAIL [EX2->u_bp] cyc=%0d en=%b pc=%h/%h idx=%0d/%0d mode=%b/%b ghr=%h/%h dot=%h/%h taken=%b/%b mis=%b/%b tidx=%0d",
                        cyc, dut.u_bp.train_en, dut.u_bp.train_pc, exp_pc,
                        dut.u_bp.train_index, exp_idx, dut.u_bp.train_mode, exp_mode,
                        dut.u_bp.ghr_at_pred, exp_ghr, dut.u_bp.dot_at_pred, exp_dot,
                        dut.u_bp.actual_taken, exp_taken, dut.u_bp.was_mispredict,
                        exp_mispred, dut.u_bp.tidx);
                    errs = errs + 1;
                end

                if (exp_mode === 1'b0 && mode === 1'b1) begin
                    saw_a_to_b = saw_a_to_b + 1;
                    if (dut.u_bp.do_train === 1'b0)
                        saw_gated_skip_ab = saw_gated_skip_ab + 1;
                end
                if (exp_mode === 1'b1 && mode === 1'b0)
                    saw_b_to_a = saw_b_to_a + 1;
                if ((exp_mode !== mode) && exp_mispred)
                    saw_mispred_during_switch = saw_mispred_during_switch + 1;

                // Weight[0] is the bias term; W_BITS=2 saturates to [-1,+1].
                old_w0_i = $signed(dut.u_bp.wt[exp_idx][0]);
                if (dut.u_bp.do_train) begin
                    if (exp_taken)
                        chk_post_exp_w0 <= (old_w0_i < 1) ? old_w0_i + 1 : old_w0_i;
                    else
                        chk_post_exp_w0 <= (old_w0_i > -1) ? old_w0_i - 1 : old_w0_i;
                end else begin
                    chk_post_exp_w0 <= old_w0_i;
                end
                chk_post_valid    <= 1'b1;
                chk_post_idx      <= exp_idx;
                chk_post_do_train <= dut.u_bp.do_train;
                chk_post_exp_ghr  <= {oracle_ghr[6:0], exp_taken};
                oracle_ghr        <= {oracle_ghr[6:0], exp_taken};
            end else if (dut.u_bp.train_en === 1'b1) begin
                $display("FAIL [spurious train_en] cyc=%0d", cyc);
                errs = errs + 1;
            end

            // Capture current EX2 event for validation at the next posedge.
            if (dut.ex2_valid && dut.ex2_is_branch) begin
                exp_pend    <= 1'b1;
                exp_pc      <= dut.ex2_pc;
                exp_idx     <= dut.ex2_bp_index;
                exp_mode    <= dut.ex2_mode;
                exp_ghr     <= dut.ex2_ghr;
                exp_dot     <= dut.ex2_dot;
                exp_taken   <= dut.ex2_branch_taken;
                exp_mispred <= dut.ex2_mispredict;
                branch_resolutions = branch_resolutions + 1;
            end else begin
                exp_pend <= 1'b0;
            end
        end
    end

    // Predictor NBAs at posedge have settled by this negedge.
    always @(negedge clk) begin
        if (!rst && chk_post_valid) begin
            got_w0_i = $signed(dut.u_bp.wt[chk_post_idx][0]);
            if (got_w0_i !== chk_post_exp_w0) begin
                $display("FAIL [weight post-edge] cyc=%0d idx=%0d do_train=%b got=%0d expected=%0d",
                    cyc, chk_post_idx, chk_post_do_train, got_w0_i, chk_post_exp_w0);
                errs = errs + 1;
            end
            if (dut.u_bp.ghr !== chk_post_exp_ghr) begin
                $display("FAIL [committed GHR] cyc=%0d got=%08b expected=%08b",
                    cyc, dut.u_bp.ghr, chk_post_exp_ghr);
                errs = errs + 1;
            end
            saw_wt_checked = saw_wt_checked + 1;
        end
    end

    initial begin
        rst = 1'b1;
        mode = 1'b0;
        repeat (4) @(negedge clk);
        rst = 1'b0;

        // Five-cycle toggling produces substantially more live mode crossings
        // in the built-in nested-loop program than the previous three-cycle pattern.
        for (cyc = 0; cyc < 600; cyc = cyc + 1) begin
            @(negedge clk);
            if (cyc > 0 && ((cyc % 5) == 0)) mode = ~mode;
        end

        // Allow the last registered EX2 training event and monitors to settle.
        repeat (3) @(negedge clk);
        #1;
        if (errs == 0 && branch_resolutions >= 20 &&
            saw_a_to_b >= 2 && saw_b_to_a >= 2 &&
            saw_mixed_inflight >= 2 && saw_mispred_during_switch >= 1 &&
            saw_wt_checked >= 20) begin
            $display("PASS: tb_core_runtime_mode (0 errors, branches=%0d, A->B=%0d, B->A=%0d, mixed=%0d, mispred_sw=%0d, weight_checks=%0d, gated_skip_ab=%0d)",
                branch_resolutions, saw_a_to_b, saw_b_to_a, saw_mixed_inflight,
                saw_mispred_during_switch, saw_wt_checked, saw_gated_skip_ab);
        end else begin
            $display("FAIL: tb_core_runtime_mode (errs=%0d, branches=%0d, A->B=%0d, B->A=%0d, mixed=%0d, mispred_sw=%0d, weight_checks=%0d)",
                errs, branch_resolutions, saw_a_to_b, saw_b_to_a,
                saw_mixed_inflight, saw_mispred_during_switch, saw_wt_checked);
        end
        $finish;
    end
endmodule
