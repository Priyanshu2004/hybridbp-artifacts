`timescale 1ns/1ps
// Reproducible, ILA-free Nexys A7 top for synthesis and implementation.
// BUILD_KIND: 0=fixed-A (HISTORY_LEN=4, mode forced 0),
//             1=fixed-B (HISTORY_LEN=8, mode forced 1),
//             2=runtime-selectable (HISTORY_LEN=8, synchronized mode input).
module hybridbp_release_top #(
    parameter integer BUILD_KIND = 2,
    parameter integer W_BITS = 2,
    parameter integer MEM_DEPTH = 256,
    parameter integer NUM_ENTRIES = 64,
    parameter integer INDEX_BITS = $clog2(NUM_ENTRIES),
    parameter integer HIST_LEN_POW = 4,
    parameter integer HISTORY_LEN = (BUILD_KIND == 0 ? 4 : 8),
    parameter integer BTB_WRITE_POLICY = 3,
    parameter integer THETA_SCALE_PERCENT = 100
)(
    input  wire       clk,
    input  wire       rst_btn,
    input  wire       mode,
    output wire [7:0] led
);
    (* ASYNC_REG = "TRUE" *) reg [1:0] mode_sync = 2'b00;
    always @(posedge clk) begin
        if (rst_btn)
            mode_sync <= 2'b00;
        else
            mode_sync <= {mode_sync[0], mode};
    end

    wire mode_effective = (BUILD_KIND == 0) ? 1'b0 :
                          (BUILD_KIND == 1) ? 1'b1 : mode_sync[1];

    // rst_btn is an active-high board reset, constrained as asynchronous.
    // No ILA/debug IP or debug mark attributes are instantiated in this top.
    riscv_7stage #(
        .W_BITS(W_BITS),
        .MEM_DEPTH(MEM_DEPTH),
        .ENABLE_BTB(1),
        .HISTORY_LEN(HISTORY_LEN),
        .NUM_ENTRIES(NUM_ENTRIES),
        .INDEX_BITS(INDEX_BITS),
        .HIST_LEN_POW(HIST_LEN_POW),
        .BTB_WRITE_POLICY(BTB_WRITE_POLICY),
        .HALT_ON_EBREAK(0),
        .THETA_SCALE_PERCENT(THETA_SCALE_PERCENT),
        .FORCE_TRAIN_EVERY_BRANCH(BUILD_KIND == 1)
    ) u_core (
        .clk(clk),
        .rst(rst_btn),
        .mode(mode_effective),
        .led(led)
    );

    generate
        if (BUILD_KIND < 0 || BUILD_KIND > 2) begin : g_bad_build_kind
            initial $error("BUILD_KIND must be 0, 1, or 2");
        end
        if (BUILD_KIND == 0 && HISTORY_LEN != 4) begin : g_bad_fixed_a
            initial $error("fixed-A must use HISTORY_LEN=4");
        end
        if (BUILD_KIND != 0 && HISTORY_LEN != 8) begin : g_bad_fixed_b_runtime
            initial $error("fixed-B/runtime must use HISTORY_LEN=8");
        end
        if (NUM_ENTRIES != (1 << INDEX_BITS)) begin : g_bad_entries
            initial $error("NUM_ENTRIES must equal 2^INDEX_BITS");
        end
    endgenerate
endmodule
