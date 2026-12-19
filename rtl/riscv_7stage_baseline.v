`timescale 1ns/1ps

module riscv_7stage #(
    parameter W_BITS      = 2,
    parameter MEM_DEPTH   = 256,
    parameter ENABLE_BTB  = 1,
    parameter HISTORY_LEN = 8,
    parameter NUM_ENTRIES = 2048,
    parameter INDEX_BITS  = 11,
    parameter HIST_LEN_POW = 4,
    // BTB write policy: 0 = unrestricted, 1 = lower-half filter (idx < 8),
    // 2 = upper-half filter (idx >= 8), 3 = legacy mode-coupled behavior.
    // Policy 3 is the default to preserve the original top-level behavior.
    parameter BTB_WRITE_POLICY = 3,
    // Simulation-only benchmark terminator. When enabled, EBREAK retires as
    // a stop marker (not an architectural instruction) and freezes the core.
    parameter HALT_ON_EBREAK = 0,
    parameter THETA_SCALE_PERCENT = 100,
    parameter FORCE_TRAIN_EVERY_BRANCH = 0
)(
    input  wire        clk,
    input  wire        rst,
    input  wire        mode,
    output wire [7:0]  led    // LD0-LD7: shows perf_mispreds[7:0] on Nexys A7
);
    // Internal performance counters (not exposed as ports to save I/O pins)
    reg [31:0]  perf_cycles;
    reg [31:0]  perf_retired;
    reg [31:0]  perf_branches;          // retired/resolved branches counted at WB
    reg [31:0]  perf_mispreds;          // retired branch mispredictions counted at WB
    reg [31:0]  perf_flushes;
    reg [31:0]  perf_btb_hits;          // legacy name: IF1 BTB redirect events (fetch-time)
    reg [31:0]  perf_retired_btb_hits;  // retired branches whose fetch used a BTB target
    reg         halted;

    // FIX C-3: Derive memory index width from MEM_DEPTH so that the
    // hardcoded [9:2] slice no longer silently breaks when MEM_DEPTH changes.
    localparam MEM_ADDR_BITS = $clog2(MEM_DEPTH); // e.g. 256 -> 8

    reg [31:0] imem [0:MEM_DEPTH-1];
    reg [31:0] dmem [0:MEM_DEPTH-1];
    reg [31:0] regfile [0:31];

    // Benchmark pre-loaded for synthesis (ROM inference).
    // Mirrors load_imem in the testbench so the same program runs on hardware.
    integer _i;
    initial begin
        for (_i = 0; _i < MEM_DEPTH; _i = _i + 1)
            imem[_i] = 32'h0000_0013; // NOP
        // init: x1=0, x2=50, x3=0, x5=0, x6=10
        imem[ 0] = 32'h0000_0093; // addi x1, x0, 0
        imem[ 1] = 32'h0320_0113; // addi x2, x0, 50
        imem[ 2] = 32'h0000_0193; // addi x3, x0, 0
        imem[ 3] = 32'h0000_0293; // addi x5, x0, 0
        imem[ 4] = 32'h00a0_0313; // addi x6, x0, 10
        // inner loop
        imem[ 5] = 32'h0010_8093; // addi x1, x1, 1
        imem[ 6] = 32'h0010_f213; // andi x4, x1, 1
        imem[ 7] = 32'h0002_0463; // beq  x4, x0, +8  (BRANCH_B)
        imem[ 8] = 32'h0011_8193; // addi x3, x3, 1
        imem[ 9] = 32'hfe20_98e3; // bne  x1, x2, -16 (BRANCH_A)
        // outer loop
        imem[10] = 32'h0000_0093; // addi x1, x0, 0
        imem[11] = 32'h0012_8293; // addi x5, x5, 1
        imem[12] = 32'hfe62_92e3; // bne  x5, x6, -28 (BRANCH_C)
        imem[13] = 32'h0000_0013; // NOP (halt)
    end

    localparam BTB_ENTRIES      = 16;
    localparam BTB_IDX_BITS     = 4;
    // The legacy mode-coupled BTB policy filters lower-half word indices in
    // Mode A; reads always search all slots with valid-bit/tag protection.
    localparam BTB_ENTRIES_POW  = 8;

    reg [31:0] btb_target [0:BTB_ENTRIES-1];
    reg [25:0] btb_tag    [0:BTB_ENTRIES-1];
    reg        btb_valid  [0:BTB_ENTRIES-1];

    reg [31:0] if1_pc;

    wire [BTB_IDX_BITS-1:0] btb_ridx = if1_pc[BTB_IDX_BITS+1:2];
    wire                    btb_hit  = btb_valid[btb_ridx] &&
                                       (btb_tag[btb_ridx] == if1_pc[31:6]);

    reg [31:0] if2_pc;
    reg        if2_valid;
    reg        if2_btb_used;
    reg        if2_pred;
    reg [31:0] if2_dot;
    reg [INDEX_BITS-1:0] if2_bp_index;
    reg        if2_mode;
    reg [HISTORY_LEN-1:0] if2_ghr;

    reg [31:0] id_pc, id_instr;
    reg        id_valid;
    reg        id_pred;
    reg        id_btb_used;
    reg        ex1_btb_used;
    reg        ex2_btb_used;
    reg [HISTORY_LEN-1:0]  id_ghr;
    reg [31:0] id_dot;
    reg [INDEX_BITS-1:0] id_bp_index;
    reg        id_mode;

    reg [31:0] ex1_pc, ex1_instr;
    reg [31:0] ex1_rs1_val, ex1_rs2_val;
    reg [4:0]  ex1_rd;
    reg [31:0] ex1_imm;
    reg        ex1_is_branch, ex1_is_load, ex1_is_store;
    reg        ex1_is_lui, ex1_is_auipc, ex1_is_jal;
    reg        ex1_is_jalr;                          // FIX C-1
    reg        ex1_pred;
    reg [HISTORY_LEN-1:0]  ex1_ghr;
    reg [31:0] ex1_dot;
    reg [INDEX_BITS-1:0] ex1_bp_index;
    reg        ex1_mode;
    reg        ex1_valid;

    reg [31:0] ex2_pc, ex2_instr;
    reg [31:0] ex2_alu_a, ex2_alu_b_eff;
    reg [31:0] ex2_rs2_fwd;
    reg [4:0]  ex2_rd;
    reg [31:0] ex2_imm;
    reg        ex2_is_branch, ex2_is_load, ex2_is_store;
    reg        ex2_is_lui, ex2_is_auipc, ex2_is_jal;
    reg        ex2_is_jalr;                          // FIX C-1
    reg        ex2_pred;
    reg [HISTORY_LEN-1:0]  ex2_ghr;
    reg [31:0] ex2_dot;
    reg [INDEX_BITS-1:0] ex2_bp_index;
    reg        ex2_mode;
    reg        ex2_valid;

    reg [31:0] mem_alu_result;
    reg [4:0]  mem_rd;
    reg        mem_is_load, mem_is_store;
    reg [31:0] mem_rs2_val;
    reg [31:0] mem_dot;
    reg [31:0] mem_instr;
    reg        mem_is_branch;
    reg        mem_mispredict;
    reg        mem_btb_used;
    reg        mem_valid;

    reg [31:0] wb_data;
    reg [4:0]  wb_rd;
    reg        wb_we;
    reg [31:0] wb_instr;
    reg        wb_is_branch;
    reg        wb_mispredict;
    reg        wb_btb_used;
    reg        wb_valid;

    wire        bp_prediction;
    wire        bp_pred_comb;
    wire [1:0]  bp_confidence;
    wire [31:0] bp_dot_out;
    wire [31:0] bp_dot_comb;
    wire [HISTORY_LEN-1:0] bp_ghr_out;
    wire [INDEX_BITS-1:0]  bp_pred_index;
    wire [HISTORY_LEN-1:0] bp_pred_ghr;
    reg         bp_train_en;
    reg [31:0]  bp_train_pc;
    reg [INDEX_BITS-1:0] bp_train_index;
    reg         bp_train_mode;
    reg [HISTORY_LEN-1:0]  bp_ghr_at_pred;
    reg         bp_actual_taken;
    reg         bp_was_mispredict;

    compactNovelBP_hybrid #(
        .HISTORY_LEN  (HISTORY_LEN),
        .NUM_ENTRIES  (NUM_ENTRIES),
        .INDEX_BITS   (INDEX_BITS),
        .W_BITS       (W_BITS),
        .HIST_LEN_POW (HIST_LEN_POW),
        .THETA_SCALE_PERCENT (THETA_SCALE_PERCENT),
        .FORCE_TRAIN_EVERY_BRANCH (FORCE_TRAIN_EVERY_BRANCH)
    ) u_bp (
        .clk           (clk),
        .rst           (rst),
        .mode          (mode),
        .pred_pc       (if1_pc),
        .prediction    (bp_prediction),
        .pred_comb_out (bp_pred_comb),
        .pred_index_out(bp_pred_index),
        .pred_ghr_comb_out(bp_pred_ghr),
        .confidence    (bp_confidence),
        .dot_out       (bp_dot_out),
        .dot_comb_out  (bp_dot_comb),
        .ghr_out       (bp_ghr_out),
        .train_en      (bp_train_en),
        .train_pc      (bp_train_pc),
        .train_index   (bp_train_index),
        .train_mode    (bp_train_mode),
        .ghr_at_pred   (bp_ghr_at_pred),
        .dot_at_pred   (mem_dot),
        .actual_taken  (bp_actual_taken),
        .was_mispredict(bp_was_mispredict)
    );

    wire [6:0] id_opcode = id_instr[6:0];
    wire [4:0] id_rs1w   = id_instr[19:15];
    wire [4:0] id_rs2w   = id_instr[24:20];
    wire [4:0] id_rdw    = id_instr[11:7];
    wire [2:0] id_funct3 = id_instr[14:12];

    wire id_is_branch = (id_opcode == 7'b1100011);
    wire id_is_load   = (id_opcode == 7'b0000011);
    wire id_is_store  = (id_opcode == 7'b0100011);
    wire id_is_lui    = (id_opcode == 7'b0110111);
    wire id_is_auipc  = (id_opcode == 7'b0010111);
    wire id_is_jal    = (id_opcode == 7'b1101111);
    wire id_is_jalr   = (id_opcode == 7'b1100111);

    wire [31:0] id_imm_b = {{20{id_instr[31]}}, id_instr[7],
                             id_instr[30:25], id_instr[11:8], 1'b0};
    wire [31:0] id_imm_i = {{21{id_instr[31]}}, id_instr[30:20]};
    wire [31:0] id_imm_s = {{21{id_instr[31]}}, id_instr[30:25], id_instr[11:7]};
    wire [31:0] id_imm_u = {id_instr[31:12], 12'b0};
    wire [31:0] id_imm_j = {{12{id_instr[31]}}, id_instr[19:12],
                             id_instr[20], id_instr[30:21], 1'b0};

    wire [31:0] id_imm_sel = id_is_branch              ? id_imm_b :
                             id_is_load                 ? id_imm_i :
                             id_is_store                ? id_imm_s :
                             (id_is_lui | id_is_auipc)  ? id_imm_u :
                             id_is_jal                  ? id_imm_j :
                             id_is_jalr                 ? id_imm_i :
                                                          id_imm_i;

    wire [31:0] id_branch_target = id_pc + id_imm_b;

    wire [6:0] ex2_funct7 = ex2_instr[31:25];
    wire [2:0] ex2_funct3 = ex2_instr[14:12];
    wire signed [31:0] ex2_sa = $signed(ex2_alu_a);

    // FIX C-1: JALR return address is pc+4 (same as JAL); the jump target
    // is computed separately as (rs1+imm)&~1 and used only for PC redirect.
    wire [31:0] ex2_alu_result =
        ex2_is_lui                                      ? ex2_imm :
        ex2_is_auipc                                    ? ex2_pc + ex2_imm :
        ex2_is_jal                                      ? ex2_pc + 4 :
        ex2_is_jalr                                     ? ex2_pc + 4 :
        (ex2_funct3==3'b000 && ex2_funct7==7'b0100000) ? ex2_alu_a - ex2_alu_b_eff :
        (ex2_funct3==3'b000)                            ? ex2_alu_a + ex2_alu_b_eff :
        (ex2_funct3==3'b010)                            ? {{31{1'b0}}, ex2_sa < $signed(ex2_alu_b_eff)} :
        (ex2_funct3==3'b011)                            ? {{31{1'b0}}, ex2_alu_a < ex2_alu_b_eff} :
        (ex2_funct3==3'b100)                            ? ex2_alu_a ^ ex2_alu_b_eff :
        (ex2_funct3==3'b110)                            ? ex2_alu_a | ex2_alu_b_eff :
        (ex2_funct3==3'b111)                            ? ex2_alu_a & ex2_alu_b_eff :
        (ex2_funct3==3'b001)                            ? ex2_alu_a << ex2_alu_b_eff[4:0] :
        (ex2_funct3==3'b101 && ex2_funct7==7'b0100000) ? $signed(ex2_alu_a) >>> ex2_alu_b_eff[4:0] :
        (ex2_funct3==3'b101)                            ? ex2_alu_a >> ex2_alu_b_eff[4:0] :
                                                          ex2_alu_a + ex2_alu_b_eff;

    // FIX C-1: JALR jump target = (rs1 + imm) & ~1.
    // ex2_alu_a = forwarded rs1, ex2_alu_b_eff = imm (non-rtype path).
    wire [31:0] ex2_jalr_target = (ex2_alu_a + ex2_alu_b_eff) & ~32'h1;

    wire        fw_ex2_we  = ex2_valid & ~ex2_is_branch & ~ex2_is_store & (ex2_rd != 5'b0);
    wire [31:0] fw_ex2_val = ex2_alu_result;
    wire        fw_mem_we  = mem_valid & ~mem_is_store & (mem_rd != 5'b0);
    wire [31:0] fw_mem_val = mem_alu_result;
    // WB forwarding is required when a consumer reaches EX2 while its
    // producer is in WB.  The ID->EX1 capture bypass alone is not sufficient:
    // that capture occurs one cycle before the producer reaches WB.
    wire        fw_wb_we  = wb_we & (wb_rd != 5'b0);
    wire [31:0] fw_wb_val = wb_data;

    wire [4:0] ex1_rs1 = ex1_instr[19:15];
    wire [4:0] ex1_rs2 = ex1_instr[24:20];

    // Nearest older producer wins: EX2, then MEM, then WB, then captured RF.
    wire [31:0] fw_a = (fw_ex2_we && ex2_rd == ex1_rs1) ? fw_ex2_val :
                       (fw_mem_we && mem_rd == ex1_rs1)  ? fw_mem_val :
                       (fw_wb_we  && wb_rd  == ex1_rs1)  ? fw_wb_val  :
                                                           ex1_rs1_val;

    wire [31:0] fw_b_raw = (fw_ex2_we && ex2_rd == ex1_rs2) ? fw_ex2_val :
                           (fw_mem_we && mem_rd == ex1_rs2)  ? fw_mem_val :
                           (fw_wb_we  && wb_rd  == ex1_rs2)  ? fw_wb_val  :
                                                               ex1_rs2_val;

    wire ex1_is_rtype_w = (ex1_instr[6:0] == 7'b0110011);
    wire [31:0] fw_b = (ex1_is_rtype_w | ex1_is_branch) ? fw_b_raw : ex1_imm;

    wire ex2_branch_taken =
        ex2_is_branch ? (
            (ex2_funct3==3'b000) ? (ex2_alu_a == ex2_rs2_fwd) :
            (ex2_funct3==3'b001) ? (ex2_alu_a != ex2_rs2_fwd) :
            (ex2_funct3==3'b100) ? (ex2_sa <  $signed(ex2_rs2_fwd)) :
            (ex2_funct3==3'b101) ? (ex2_sa >= $signed(ex2_rs2_fwd)) :
            (ex2_funct3==3'b110) ? (ex2_alu_a <  ex2_rs2_fwd) :
            (ex2_funct3==3'b111) ? (ex2_alu_a >= ex2_rs2_fwd) :
                                   1'b0
        ) : 1'b0;

    wire [31:0] ex2_branch_target  = ex2_pc + ex2_imm;
    wire        ex2_mispredict     = ex2_valid & ex2_is_branch & (ex2_branch_taken != ex2_pred);

    // FIX C-1: JALR always causes a redirect; fold it into the flush signal.
    wire        ex2_jalr_redirect  = ex2_valid & ex2_is_jalr;
    wire        flush              = ex2_mispredict | ex2_jalr_redirect;
    wire [31:0] redirect_pc        = ex2_jalr_redirect  ? ex2_jalr_target :
                                     ex2_branch_taken   ? ex2_branch_target :
                                                          ex2_pc + 4;

    wire ex1_writes_reg = ex1_valid & ~ex1_is_branch & ~ex1_is_store & (ex1_rd != 5'b0);

    // FIX C-1 + M-5: Unified stall logic.
    //   id_ctrl_reads_ex1 - branch or JALR in ID needs a register that EX1 is
    //     writing (any instruction, not just loads).  One stall lets EX2
    //     forwarding cover the value.
    //   load_use_hazard   - any instruction in ID reads a register that EX1 is
    //     loading.  Load data is not available until after MEM, so a stall is
    //     required even for non-branch consumers.
    wire id_ctrl_reads_ex1 = id_valid & (id_is_branch | id_is_jalr) &
                              ((ex1_writes_reg && (ex1_rd == id_rs1w)) |
                               (ex1_writes_reg && (ex1_rd == id_rs2w)));

    wire load_use_hazard   = ex1_valid & ex1_is_load & (ex1_rd != 5'b0) & id_valid &
                              ((ex1_rd == id_rs1w) | (ex1_rd == id_rs2w));

    wire stall_pipeline = id_ctrl_reads_ex1 | load_use_hazard;

    wire id_redirect = id_valid & id_is_branch & id_pred & ~id_btb_used & ~flush & ~stall_pipeline;

    wire [3:0] flush_valid_count = (ex1_valid ? 4'd1 : 4'd0) +
                                   (id_valid  ? 4'd1 : 4'd0) +
                                   (if2_valid ? 4'd1 : 4'd0) +
                                   1;

    // An ID-stage redirect is older than the instruction currently in IF1.
    // If both redirects coincide, the younger IF1 BTB redirect must be
    // suppressed: the IF1 instruction is invalidated by id_redirect and must
    // not override the older branch's target.
    wire btb_redirect_ok = ENABLE_BTB & bp_pred_comb & btb_hit & ~id_redirect;

    // Keep predictor mode and BTB write policy independently configurable for
    // controlled experiments. Policy 3 preserves the historical behavior.
    // EBREAK is used only as a deterministic testbench stop marker when
    // HALT_ON_EBREAK=1. The marker is recognized at WB after older instructions
    // have committed; it is not included in perf_retired.
    wire halt_retire = HALT_ON_EBREAK && wb_valid && (wb_instr == 32'h0010_0073);

    wire btb_write_allowed =
        (BTB_WRITE_POLICY == 0) ? 1'b1 :
        (BTB_WRITE_POLICY == 1) ? (ex2_pc[BTB_IDX_BITS+1:2] < BTB_ENTRIES_POW) :
        (BTB_WRITE_POLICY == 2) ? (ex2_pc[BTB_IDX_BITS+1:2] >= BTB_ENTRIES_POW) :
        (BTB_WRITE_POLICY == 3) ?
            (ex2_mode | (ex2_pc[BTB_IDX_BITS+1:2] < BTB_ENTRIES_POW)) :
                                  1'b0;

    integer init_i;

    always @(posedge clk or posedge rst) begin : pipe_seq
        if (rst) begin
            if1_pc         <= 32'h0;
            if2_pc         <= 0; if2_valid    <= 0; if2_btb_used <= 0; if2_pred <= 0; if2_dot <= 0;
            if2_bp_index   <= 0; if2_mode     <= 0; if2_ghr <= 0;
            id_pc          <= 0; id_instr     <= 0; id_valid     <= 0; id_pred  <= 0; id_ghr  <= 0;
            id_btb_used    <= 0; id_dot       <= 0; id_bp_index  <= 0; id_mode <= 0;
            ex1_pc         <= 0; ex1_instr    <= 0; ex1_valid    <= 0; ex1_btb_used <= 0;
            ex1_rs1_val    <= 0; ex1_rs2_val  <= 0; ex1_rd       <= 0; ex1_imm  <= 0;
            ex1_ghr        <= 0; ex1_dot      <= 0;
            ex1_bp_index   <= 0; ex1_mode     <= 0;
            ex1_is_branch  <= 0; ex1_is_load  <= 0; ex1_is_store <= 0;
            ex1_is_lui     <= 0; ex1_is_auipc <= 0; ex1_is_jal   <= 0;
            ex1_is_jalr    <= 0; ex1_pred     <= 0;
            ex2_pc         <= 0; ex2_instr    <= 0; ex2_valid    <= 0; ex2_btb_used <= 0;
            ex2_alu_a      <= 0; ex2_alu_b_eff<= 0; ex2_rs2_fwd  <= 0;
            ex2_rd         <= 0; ex2_imm      <= 0; ex2_ghr      <= 0; ex2_dot  <= 0;
            ex2_bp_index   <= 0; ex2_mode     <= 0;
            ex2_is_branch  <= 0; ex2_is_load  <= 0; ex2_is_store <= 0;
            ex2_is_lui     <= 0; ex2_is_auipc <= 0; ex2_is_jal   <= 0;
            ex2_is_jalr    <= 0; ex2_pred     <= 0;
            mem_alu_result <= 0; mem_rd       <= 0; mem_is_load  <= 0; mem_is_store <= 0;
            mem_rs2_val    <= 0; mem_valid    <= 0; mem_dot      <= 0; mem_instr <= 0;
            mem_is_branch  <= 0; mem_mispredict <= 0; mem_btb_used <= 0;
            wb_data        <= 0; wb_rd        <= 0; wb_we        <= 0; wb_valid <= 0;
            wb_instr       <= 0; wb_is_branch <= 0; wb_mispredict <= 0; wb_btb_used <= 0;
            bp_train_en    <= 0;
            bp_train_index <= 0;
            bp_train_mode  <= 0;
            halted         <= 1'b0;
            perf_cycles    <= 0; perf_retired <= 0; perf_branches <= 0;
            perf_mispreds  <= 0; perf_flushes <= 0; perf_btb_hits <= 0;
            perf_retired_btb_hits <= 0;
            for (init_i = 0; init_i < 32; init_i = init_i+1)
                regfile[init_i] <= 0;
            for (init_i = 0; init_i < BTB_ENTRIES; init_i = init_i+1) begin
                btb_valid [init_i] <= 0;
                btb_tag   [init_i] <= 0;
                btb_target[init_i] <= 0;
            end
        end else if (!halted) begin

            // The instruction already in WB commits on this edge. This is
            // intentionally performed before the halt-event branch below so
            // the instruction immediately preceding the EBREAK marker cannot
            // lose its writeback.
            if (wb_we && wb_rd != 5'b0)
                regfile[wb_rd] <= wb_data;

            // Retirement and branch statistics are counted at WB, not at a
            // register-file snapshot or at fetch/EX2. EBREAK is the stop marker.
            if (wb_valid && !(HALT_ON_EBREAK && (wb_instr == 32'h0010_0073))) begin
                perf_retired <= perf_retired + 1;
                if (wb_is_branch) begin
                    perf_branches <= perf_branches + 1;
                    if (wb_mispredict)
                        perf_mispreds <= perf_mispreds + 1;
                    if (wb_btb_used)
                        perf_retired_btb_hits <= perf_retired_btb_hits + 1;
                end
            end

            if (halt_retire) begin
                // The stop marker has reached WB. Older instructions have
                // committed; squash younger pipeline contents and freeze.
                halted         <= 1'b1;
                perf_cycles    <= perf_cycles + 1;
                if2_valid      <= 1'b0;
                if2_btb_used   <= 1'b0;
                id_valid       <= 1'b0;
                id_btb_used    <= 1'b0;
                ex1_valid      <= 1'b0;
                ex2_valid      <= 1'b0;
                mem_valid      <= 1'b0;
                wb_valid       <= 1'b0;
                wb_we          <= 1'b0;
                bp_train_en    <= 1'b0;
            end else begin
                wb_rd         <= mem_rd;
                wb_we         <= mem_valid & ~mem_is_store & (mem_rd != 5'b0);
                wb_data       <= mem_is_load ? dmem[mem_alu_result[MEM_ADDR_BITS+1:2]] : mem_alu_result;
                wb_valid      <= mem_valid;
                wb_instr      <= mem_instr;
                wb_is_branch  <= mem_is_branch;
                wb_mispredict <= mem_mispredict;
                wb_btb_used   <= mem_btb_used;

                // Store side effects occur for the valid instruction in EX2.
                if (ex2_valid & ex2_is_store)
                    dmem[ex2_alu_result[MEM_ADDR_BITS+1:2]] <= ex2_rs2_fwd;

                mem_alu_result <= ex2_alu_result;
                mem_rd         <= ex2_rd;
                mem_is_load    <= ex2_is_load;
                mem_is_store   <= ex2_is_store;
                mem_rs2_val    <= ex2_rs2_fwd;
                mem_dot        <= ex2_dot;
                mem_instr      <= ex2_instr;
                mem_is_branch  <= ex2_is_branch;
                mem_mispredict <= ex2_mispredict;
                mem_btb_used   <= ex2_btb_used;
                // The EX2 instruction itself is older than the redirect and
                // must continue to WB. Only younger stages are flushed.
                mem_valid      <= ex2_valid;

                bp_train_en       <= ex2_valid & ex2_is_branch;
                bp_train_pc       <= ex2_pc;
                bp_train_index    <= ex2_bp_index;
                bp_train_mode     <= ex2_mode;
                bp_ghr_at_pred    <= ex2_ghr;
                bp_actual_taken   <= ex2_branch_taken;
                bp_was_mispredict <= ex2_mispredict;

                if (ex2_valid & ex2_is_branch & ex2_branch_taken & btb_write_allowed) begin
                    btb_target[ex2_pc[BTB_IDX_BITS+1:2]] <= ex2_branch_target;
                    btb_tag   [ex2_pc[BTB_IDX_BITS+1:2]] <= ex2_pc[31:6];
                    btb_valid [ex2_pc[BTB_IDX_BITS+1:2]] <= 1'b1;
                end

                // Flush accounting remains a resolution-time event count.
                if (ex2_valid & ex2_is_branch & ex2_mispredict)
                    perf_flushes <= perf_flushes + {28'b0, flush_valid_count};
                else if (ex2_jalr_redirect)
                    perf_flushes <= perf_flushes + {28'b0, flush_valid_count};

                if (flush) begin
                    ex2_valid   <= 1'b0;
                    ex2_is_jalr <= 1'b0;
                end else begin
                    ex2_pc         <= ex1_pc;
                    ex2_instr      <= ex1_instr;
                    ex2_alu_a      <= fw_a;
                    ex2_alu_b_eff  <= fw_b;
                    ex2_rs2_fwd    <= fw_b_raw;
                    ex2_rd         <= ex1_rd;
                    ex2_imm        <= ex1_imm;
                    ex2_is_branch  <= ex1_is_branch;
                    ex2_is_load    <= ex1_is_load;
                    ex2_is_store   <= ex1_is_store;
                    ex2_is_lui     <= ex1_is_lui;
                    ex2_is_auipc   <= ex1_is_auipc;
                    ex2_is_jal     <= ex1_is_jal;
                    ex2_is_jalr    <= ex1_is_jalr;
                    ex2_pred       <= ex1_pred;
                    ex2_ghr        <= ex1_ghr;
                    ex2_dot        <= ex1_dot;
                    ex2_bp_index   <= ex1_bp_index;
                    ex2_mode       <= ex1_mode;
                    ex2_btb_used   <= ex1_btb_used;
                    ex2_valid      <= ex1_valid;
                end

                if (flush || stall_pipeline) begin
                    ex1_valid   <= 1'b0;
                    ex1_is_jalr <= 1'b0;
                end else begin
                    ex1_pc        <= id_pc;
                    ex1_instr     <= id_instr;
                    ex1_rs1_val   <= (wb_we && (wb_rd == id_rs1w) && |id_rs1w) ? wb_data : regfile[id_rs1w];
                    ex1_rs2_val   <= (wb_we && (wb_rd == id_rs2w) && |id_rs2w) ? wb_data : regfile[id_rs2w];
                    ex1_rd        <= (id_is_branch | id_is_store) ? 5'b0 : id_rdw;
                    ex1_imm       <= id_imm_sel;
                    ex1_is_branch <= id_is_branch;
                    ex1_is_load   <= id_is_load;
                    ex1_is_store  <= id_is_store;
                    ex1_is_lui    <= id_is_lui;
                    ex1_is_auipc  <= id_is_auipc;
                    ex1_is_jal    <= id_is_jal;
                    ex1_is_jalr   <= id_is_jalr;
                    ex1_pred      <= id_pred;
                    ex1_ghr       <= id_ghr;
                    ex1_dot       <= id_dot;
                    ex1_bp_index  <= id_bp_index;
                    ex1_mode      <= id_mode;
                    ex1_btb_used  <= id_btb_used;
                    ex1_valid    <= id_valid;
                end

                if (flush) begin
                    id_valid    <= 1'b0;
                    id_btb_used <= 1'b0;
                end else if (stall_pipeline) begin
                    // Hold ID while the dependency is resolved.
                end else begin
                    id_pc       <= if2_pc;
                    id_instr    <= if2_valid ? imem[if2_pc[MEM_ADDR_BITS+1:2]] : 32'h0000_0013;
                    id_pred     <= if2_pred;
                    // GHR is part of the prediction snapshot. Do not sample
                    // the predictor's live/registered GHR here: IF2 may have
                    // been held during a dependency stall while older branches
                    // update the global history.
                    id_ghr      <= if2_ghr;
                    id_dot      <= if2_dot;
                    id_bp_index <= if2_bp_index;
                    id_mode     <= if2_mode;
                    id_valid    <= if2_valid;
                    id_btb_used <= if2_btb_used;
                end
                if (id_redirect) id_valid <= 1'b0;

                if (flush) begin
                    if2_valid    <= 1'b0;
                    if2_btb_used <= 1'b0;
                    if1_pc       <= redirect_pc;
                end else if (stall_pipeline) begin
                    if2_btb_used <= if2_btb_used;
                end else begin
                    if2_pc    <= if1_pc;
                    if2_valid <= 1'b1;
                    if2_pred     <= bp_pred_comb;
                    if2_dot      <= bp_dot_comb;
                    if2_bp_index <= bp_pred_index;
                    if2_mode     <= mode;
                    if2_ghr      <= bp_pred_ghr;

                    if (id_redirect) if2_valid <= 1'b0;

                    if (btb_redirect_ok) begin
                        if1_pc        <= btb_target[btb_ridx];
                        if2_btb_used  <= 1'b1;
                        perf_btb_hits <= perf_btb_hits + 1;
                    end else if (id_valid & id_is_branch & id_pred & ~id_btb_used) begin
                        if1_pc       <= id_branch_target;
                        if2_btb_used <= 1'b0;
                    end else begin
                        if1_pc       <= if1_pc + 4;
                        if2_btb_used <= 1'b0;
                    end
                end

                perf_cycles <= perf_cycles + 1;
            end
        end
    end

    // ---- ILA Debug signals (mark_debug forces ILA insertion) ----
    wire        dbg_flush         = flush;
    wire        dbg_mispredict    = ex2_mispredict;
    wire        dbg_bp_pred       = bp_pred_comb;
    wire        dbg_was_mispredict= ex2_mispredict;
    wire [31:0] dbg_if1_pc        = if1_pc;
    wire [31:0] dbg_ex2_pc        = ex2_pc;
    wire [HISTORY_LEN-1:0] dbg_ghr = bp_ghr_out;
    wire        dbg_btb_hit       = btb_hit;
    wire [31:0] dbg_bp_dot        = bp_dot_out;
    wire [7:0]  dbg_mispreds      = perf_mispreds[7:0];
    wire [7:0]  dbg_cycles        = perf_cycles[7:0];
    wire [7:0]  dbg_btb_hits      = perf_btb_hits[7:0];

    // Hierarchically readable performance counters for simulation testbenches:
    // perf_btb_hits is fetch-time IF1 BTB redirect events; use
    // perf_retired_btb_hits for the branch-retirement-aligned BTB-use metric.
    assign led = perf_mispreds[7:0];

endmodule