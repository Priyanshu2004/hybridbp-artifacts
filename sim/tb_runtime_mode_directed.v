`timescale 1ns/1ps
module tb_runtime_mode_directed;
    reg         clk = 0, rst = 1, mode = 0;
    reg  [31:0] pred_pc = 32'h0;
    wire        prediction, pred_comb_out;
    wire [5:0]  pred_index_out;
    wire [7:0]  pred_ghr_comb_out, ghr_out;
    wire [1:0]  confidence;
    wire [31:0] dot_out, dot_comb_out;
    reg         train_en = 0, train_mode = 0, actual_taken = 0, was_mispredict = 0;
    reg  [31:0] train_pc = 32'h0, dot_at_pred = 32'h0;
    reg  [5:0]  train_index = 6'd0;
    reg  [7:0]  ghr_at_pred = 8'h0;

    compactNovelBP_hybrid #(
        .HISTORY_LEN(8), .NUM_ENTRIES(64), .INDEX_BITS(6),
        .W_BITS(2), .HIST_LEN_POW(4), .THETA_SCALE_PERCENT(100),
        .FORCE_TRAIN_EVERY_BRANCH(0)
    ) dut (
        .clk(clk), .rst(rst), .mode(mode), .pred_pc(pred_pc),
        .prediction(prediction), .pred_comb_out(pred_comb_out),
        .pred_index_out(pred_index_out), .pred_ghr_comb_out(pred_ghr_comb_out),
        .confidence(confidence), .dot_out(dot_out), .dot_comb_out(dot_comb_out),
        .ghr_out(ghr_out), .train_en(train_en), .train_pc(train_pc),
        .train_index(train_index), .train_mode(train_mode),
        .ghr_at_pred(ghr_at_pred), .dot_at_pred(dot_at_pred),
        .actual_taken(actual_taken), .was_mispredict(was_mispredict)
    );

    always #5 clk = ~clk;
    integer errs = 0;
    reg [5:0] idx_a, idx_b;

    task step; begin @(posedge clk); #1; end endtask
    task shift_bit(input b);
        begin
            train_en = 1; train_pc = 32'h100; train_index = 6'd0; train_mode = 0;
            ghr_at_pred = 8'h00; dot_at_pred = 0; actual_taken = b; was_mispredict = 0;
            step(); train_en = 0;
        end
    endtask

    initial begin
        rst = 1; step(); step(); rst = 0;
        shift_bit(1); shift_bit(0); shift_bit(1); shift_bit(1);
        shift_bit(0); shift_bit(1); shift_bit(1); shift_bit(0);
        pred_pc = 32'h24; mode = 0; #1; idx_a = pred_index_out;
        if (pred_ghr_comb_out !== 8'b10110110) errs = errs + 1;
        if (idx_a !== 6'd15) errs = errs + 1;
        mode = 1; #1; idx_b = pred_index_out;
        if (idx_b !== 6'd61) errs = errs + 1;
        mode = 1; train_en = 1; train_pc = 32'h24; train_index = idx_a; train_mode = 0;
        ghr_at_pred = 8'hAA; dot_at_pred = 0; actual_taken = 1; was_mispredict = 1;
        step(); train_en = 0; #1;
        if (pred_ghr_comb_out !== 8'b01101101) errs = errs + 1;
        if (errs == 0) $display("PASS: tb_runtime_mode_directed (0 errors)");
        else           $display("FAIL: tb_runtime_mode_directed (%0d errors)", errs);
        $finish;
    end
endmodule
