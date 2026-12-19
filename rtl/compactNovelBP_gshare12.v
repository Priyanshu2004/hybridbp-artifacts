`timescale 1ns/1ps
// Drop-in replacement for compactNovelBP_hybrid with the SAME port list, so it
// plugs into riscv_7stage_clean.v / tb_prog.v / tb_prog2.v unmodified and gets
// the exact same pipeline timing (fetch/resolve latency, committed-only
// training) as the real HybridBP predictor -- a pipeline-accurate comparison,
// not an idealized/sequential software approximation.
//
// Implements a simple 2-bit saturating-counter table, either:
//   BASELINE_GSHARE=0: bimodal (indexed by PC only)
//   BASELINE_GSHARE=1: gshare  (indexed by PC xor a BASELINE_GHR_BITS-wide GHR)
// at a storage budget set by BASELINE_ENTRIES (2 bits/entry) plus, for gshare,
// BASELINE_GHR_BITS of history register, matched to HybridBP's own
// storage_bits budget (2632 bits for the default HISTORY_LEN=8/NUM_ENTRIES=64
// config). `mode` is accepted for port compatibility but unused: this is a
// single fixed predictor, not a runtime-selectable one.
module compactNovelBP_hybrid #(
    parameter HISTORY_LEN   = 8,
    parameter NUM_ENTRIES   = 64,
    parameter INDEX_BITS    = 6,
    parameter W_BITS        = 2,
    parameter HIST_LEN_POW  = 4,
    parameter THETA_SCALE_PERCENT = 100,
    parameter FORCE_TRAIN_EVERY_BRANCH = 0,
    parameter BASELINE_ENTRIES  = 1310,
    parameter BASELINE_GSHARE   = 1,
    parameter BASELINE_GHR_BITS = 12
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
    input  wire [31:0]            train_pc,
    input  wire [INDEX_BITS-1:0]  train_index,
    input  wire                   train_mode,
    input  wire [HISTORY_LEN-1:0] ghr_at_pred,
    input  wire [31:0]            dot_at_pred,
    input  wire                   actual_taken,
    input  wire                   was_mispredict
);
    localparam CBITS = $clog2(BASELINE_ENTRIES);

    reg [1:0] ctr [0:BASELINE_ENTRIES-1];
    reg [BASELINE_GHR_BITS-1:0] bghr;
    integer i;

    // Prediction-time index: PC bits, optionally xor'd with the current GHR
    // (gshare), reduced to the table with a simple modulo (BASELINE_ENTRIES
    // need not be a power of two -- same "equal total storage bits" budgeting
    // used in the software baseline comparison).
    wire [31:0] pc_bits = pred_pc[31:2];
    wire [31:0] gshare_mix = BASELINE_GSHARE ? (pc_bits ^ {{(32-BASELINE_GHR_BITS){1'b0}}, bghr})
                                              : pc_bits;
    wire [31:0] pidx_full = gshare_mix % BASELINE_ENTRIES;
    wire [CBITS-1:0] pidx = pidx_full[CBITS-1:0];

    assign pred_comb_out    = ctr[pidx][1];           // MSB of the 2-bit counter = predicted taken
    assign prediction       = ctr[pidx][1];
    assign pred_index_out   = pidx[INDEX_BITS-1:0];   // carried through the pipeline as train_index
    // Cosmetic/unused downstream (no functional consumer besides the training
    // index, which is carried separately via train_index): truncate or
    // zero-extend bghr to whatever width HISTORY_LEN actually is, since
    // BASELINE_GHR_BITS can be wider than the fixed HISTORY_LEN port.
    assign pred_ghr_comb_out = bghr[HISTORY_LEN-1:0];
    assign ghr_out           = bghr[HISTORY_LEN-1:0];
    assign confidence       = 2'b00;   // unused downstream; stubbed
    assign dot_out          = 32'b0;   // unused downstream; stubbed
    assign dot_comb_out     = 32'b0;   // unused downstream; stubbed

    wire [CBITS-1:0] tidx = train_index[CBITS-1:0];

    always @(posedge clk or posedge rst) begin
        if (rst) begin
            for (i = 0; i < BASELINE_ENTRIES; i = i + 1) ctr[i] <= 2'b01; // weakly not-taken
            bghr <= {BASELINE_GHR_BITS{1'b0}};
        end else if (train_en) begin
            if (actual_taken) begin
                if (ctr[tidx] != 2'b11) ctr[tidx] <= ctr[tidx] + 2'b01;
            end else begin
                if (ctr[tidx] != 2'b00) ctr[tidx] <= ctr[tidx] - 2'b01;
            end
            if (BASELINE_GSHARE)
                bghr <= {bghr[BASELINE_GHR_BITS-2:0], actual_taken};
        end
    end
endmodule
