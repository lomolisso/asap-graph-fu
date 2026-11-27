// bf16 operator modules instantiated by the generated RTL. The float cores are Synopsys DesignWare (not included).
module dw_bf16_add(input wire [15:0] a, input wire [15:0] b, output wire [15:0] out);
  wire [7:0] status_unused;
  DW_fp_add #(.sig_width(7), .exp_width(8), .ieee_compliance(0)) u_dw (.a(a), .b(b), .rnd(3'b000), .z(out), .status(status_unused));
endmodule
module dw_bf16_subtract(input wire [15:0] a, input wire [15:0] b, output wire [15:0] out);
  wire [7:0] status_unused;
  DW_fp_sub #(.sig_width(7), .exp_width(8), .ieee_compliance(0)) u_dw (.a(a), .b(b), .rnd(3'b000), .z(out), .status(status_unused));
endmodule
module dw_bf16_multiply(input wire [15:0] a, input wire [15:0] b, output wire [15:0] out);
  wire [7:0] status_unused;
  DW_fp_mult #(.sig_width(7), .exp_width(8), .ieee_compliance(0)) u_dw (.a(a), .b(b), .rnd(3'b000), .z(out), .status(status_unused));
endmodule
module dw_bf16_divide(input wire [15:0] a, input wire [15:0] b, output wire [15:0] out);
  wire [7:0] status_unused;
  DW_fp_div #(.sig_width(7), .exp_width(8), .ieee_compliance(0), .faithful_round(0)) u_dw (.a(a), .b(b), .rnd(3'b000), .z(out), .status(status_unused));
endmodule
module dw_bf16_exponential(input wire [15:0] a, output wire [15:0] out);
  wire [7:0] status_unused;
  DW_fp_exp #(.sig_width(7), .exp_width(8), .ieee_compliance(0), .arch(0)) u_dw (.a(a), .z(out), .status(status_unused));
endmodule
module dw_bf16_log(input wire [15:0] a, output wire [15:0] out);
  wire [7:0] status_unused;
  DW_fp_ln #(.sig_width(7), .exp_width(8), .ieee_compliance(0), .extra_prec(0), .arch(0)) u_dw (.a(a), .z(out), .status(status_unused));
endmodule
module maximum_bf16_glue (
  input [15:0] a0,
  input [15:0] a1,
  output [15:0] z
);
  wire [15:0] g0 = (~(|a0[14:7])) ? {a0[15], 15'b000000000000000} : a0;
  wire [15:0] g1 = (~(|a1[14:7])) ? {a1[15], 15'b000000000000000} : a1;
  (* keep *) wire [15:0] c0_a0 = g0;
  (* keep *) wire [15:0] c0_a1 = g1;
  (* keep *) wire [0:0] c0_z;
  DW_fp_cmp #(.exp_width(8), .ieee_compliance(1), .sig_width(7)) u_c0 (.a(c0_a0), .aeqb(), .agtb(), .altb(c0_z), .b(c0_a1), .status0(), .status1(), .unordered(), .z0(), .z1(), .zctr(1'b0));
  wire [0:0] g2 = (&g0[14:7]) & (|g0[6:0]);
  wire [0:0] g3 = (&g1[14:7]) & (|g1[6:0]);
  wire [0:0] g4 = ~(|g0[14:0]);
  wire [0:0] g5 = ~(|g1[14:0]);
  wire [15:0] g6 = c0_z ? g1 : g0;
  wire [15:0] g7 = g0[15] ? g1 : g0;
  wire [15:0] g8 = (g4 & g5) ? g7 : g6;
  wire [15:0] g9 = (g2 | g3) ? 16'd32704 : g8;
  assign z = g9;
endmodule

module maximum_bf16(input wire [15:0] a, input wire [15:0] b, output wire [15:0] out);
  maximum_bf16_glue u_glue(.a0(a), .a1(b), .z(out));
endmodule
module minimum_bf16_glue (
  input [15:0] a0,
  input [15:0] a1,
  output [15:0] z
);
  wire [15:0] g0 = (~(|a0[14:7])) ? {a0[15], 15'b000000000000000} : a0;
  wire [15:0] g1 = (~(|a1[14:7])) ? {a1[15], 15'b000000000000000} : a1;
  (* keep *) wire [15:0] c0_a0 = g0;
  (* keep *) wire [15:0] c0_a1 = g1;
  (* keep *) wire [0:0] c0_z;
  DW_fp_cmp #(.exp_width(8), .ieee_compliance(1), .sig_width(7)) u_c0 (.a(c0_a0), .aeqb(), .agtb(), .altb(c0_z), .b(c0_a1), .status0(), .status1(), .unordered(), .z0(), .z1(), .zctr(1'b0));
  wire [0:0] g2 = (&g0[14:7]) & (|g0[6:0]);
  wire [0:0] g3 = (&g1[14:7]) & (|g1[6:0]);
  wire [0:0] g4 = ~(|g0[14:0]);
  wire [0:0] g5 = ~(|g1[14:0]);
  wire [15:0] g6 = c0_z ? g0 : g1;
  wire [15:0] g7 = g0[15] ? g0 : g1;
  wire [15:0] g8 = (g4 & g5) ? g7 : g6;
  wire [15:0] g9 = (g2 | g3) ? 16'd32704 : g8;
  assign z = g9;
endmodule

module minimum_bf16(input wire [15:0] a, input wire [15:0] b, output wire [15:0] out);
  minimum_bf16_glue u_glue(.a0(a), .a1(b), .z(out));
endmodule
module select_bf16(
  input wire a,
  input wire [15:0] b,
  input wire [15:0] c,
  output wire [15:0] out
);
  assign out = {a ? b[15:15] : c[15:15], a ? b[14:7] : c[14:7], a ? b[6:0] : c[6:0]};
endmodule
module negate_bf16_glue (
  input [15:0] a0,
  output [15:0] z
);
  wire [15:0] g0 = (~(|a0[14:7])) ? {a0[15], 15'b000000000000000} : a0;
  wire [15:0] g1 = {~g0[15], g0[14:0]};
  assign z = g1;
endmodule

module negate_bf16(input wire [15:0] a, output wire [15:0] out);
  negate_bf16_glue u_glue(.a0(a), .z(out));
endmodule
module abs_bf16_glue (
  input [15:0] a0,
  output [15:0] z
);
  wire [15:0] g0 = (~(|a0[14:7])) ? {a0[15], 15'b000000000000000} : a0;
  wire [15:0] g1 = {1'b0, g0[14:0]};
  assign z = g1;
endmodule

module abs_bf16(input wire [15:0] a, output wire [15:0] out);
  abs_bf16_glue u_glue(.a0(a), .z(out));
endmodule
module clamp_bf16_glue (
  input [15:0] a0,
  input [15:0] a1,
  input [15:0] a2,
  output [15:0] z
);
  wire [15:0] g0 = (~(|a1[14:7])) ? {a1[15], 15'b000000000000000} : a1;
  wire [15:0] g1 = (~(|a0[14:7])) ? {a0[15], 15'b000000000000000} : a0;
  (* keep *) wire [15:0] c0_a0 = g0;
  (* keep *) wire [15:0] c0_a1 = g1;
  (* keep *) wire [0:0] c0_z;
  DW_fp_cmp #(.exp_width(8), .ieee_compliance(1), .sig_width(7)) u_c0 (.a(c0_a0), .aeqb(), .agtb(), .altb(c0_z), .b(c0_a1), .status0(), .status1(), .unordered(), .z0(), .z1(), .zctr(1'b0));
  wire [0:0] g2 = (&g0[14:7]) & (|g0[6:0]);
  wire [0:0] g3 = (&g1[14:7]) & (|g1[6:0]);
  wire [0:0] g4 = ~(|g0[14:0]);
  wire [0:0] g5 = ~(|g1[14:0]);
  wire [15:0] g6 = c0_z ? g1 : g0;
  wire [15:0] g7 = g0[15] ? g1 : g0;
  wire [15:0] g8 = (g4 & g5) ? g7 : g6;
  wire [15:0] g9 = (g2 | g3) ? 16'd32704 : g8;
  wire [15:0] g10 = (~(|g9[14:7])) ? {g9[15], 15'b000000000000000} : g9;
  wire [15:0] g11 = (~(|a2[14:7])) ? {a2[15], 15'b000000000000000} : a2;
  (* keep *) wire [15:0] c1_a0 = g10;
  (* keep *) wire [15:0] c1_a1 = g11;
  (* keep *) wire [0:0] c1_z;
  DW_fp_cmp #(.exp_width(8), .ieee_compliance(1), .sig_width(7)) u_c1 (.a(c1_a0), .aeqb(), .agtb(), .altb(c1_z), .b(c1_a1), .status0(), .status1(), .unordered(), .z0(), .z1(), .zctr(1'b0));
  wire [0:0] g12 = (&g10[14:7]) & (|g10[6:0]);
  wire [0:0] g13 = (&g11[14:7]) & (|g11[6:0]);
  wire [0:0] g14 = ~(|g10[14:0]);
  wire [0:0] g15 = ~(|g11[14:0]);
  wire [15:0] g16 = c1_z ? g10 : g11;
  wire [15:0] g17 = g10[15] ? g10 : g11;
  wire [15:0] g18 = (g14 & g15) ? g17 : g16;
  wire [15:0] g19 = (g12 | g13) ? 16'd32704 : g18;
  assign z = g19;
endmodule

module clamp_bf16(input wire [15:0] a, input wire [15:0] b, input wire [15:0] c, output wire [15:0] out);
  clamp_bf16_glue u_glue(.a0(a), .a1(b), .a2(c), .z(out));
endmodule
module compare_lt_bf16_glue (
  input [15:0] a0,
  input [15:0] a1,
  output [0:0] z
);
  wire [15:0] g0 = (~(|a0[14:7])) ? {a0[15], 15'b000000000000000} : a0;
  wire [15:0] g1 = (~(|a1[14:7])) ? {a1[15], 15'b000000000000000} : a1;
  (* keep *) wire [15:0] c0_a0 = g0;
  (* keep *) wire [15:0] c0_a1 = g1;
  (* keep *) wire [0:0] c0_z;
  DW_fp_cmp #(.exp_width(8), .ieee_compliance(1), .sig_width(7)) u_c0 (.a(c0_a0), .aeqb(), .agtb(), .altb(c0_z), .b(c0_a1), .status0(), .status1(), .unordered(), .z0(), .z1(), .zctr(1'b0));
  assign z = c0_z;
endmodule

module compare_lt_bf16(input wire [15:0] a, input wire [15:0] b, output wire [0:0] out);
  compare_lt_bf16_glue u_glue(.a0(a), .a1(b), .z(out));
endmodule
module compare_le_bf16_glue (
  input [15:0] a0,
  input [15:0] a1,
  output [0:0] z
);
  wire [15:0] g0 = (~(|a0[14:7])) ? {a0[15], 15'b000000000000000} : a0;
  wire [15:0] g1 = (~(|a1[14:7])) ? {a1[15], 15'b000000000000000} : a1;
  (* keep *) wire [15:0] c0_a0 = g0;
  (* keep *) wire [15:0] c0_a1 = g1;
  (* keep *) wire [0:0] c0_z;
  DW_fp_cmp #(.exp_width(8), .ieee_compliance(1), .sig_width(7)) u_c0 (.a(c0_a0), .aeqb(), .agtb(), .altb(c0_z), .b(c0_a1), .status0(), .status1(), .unordered(), .z0(), .z1(), .zctr(1'b0));
  (* keep *) wire [15:0] c1_a0 = g1;
  (* keep *) wire [15:0] c1_a1 = g0;
  (* keep *) wire [0:0] c1_z;
  DW_fp_cmp #(.exp_width(8), .ieee_compliance(1), .sig_width(7)) u_c1 (.a(c1_a0), .aeqb(), .agtb(), .altb(c1_z), .b(c1_a1), .status0(), .status1(), .unordered(), .z0(), .z1(), .zctr(1'b0));
  wire [0:0] g2 = (&g0[14:7]) & (|g0[6:0]);
  wire [0:0] g3 = (&g1[14:7]) & (|g1[6:0]);
  wire [0:0] g4 = g2 | g3;
  wire [0:0] g5 = ~c1_z & ~g4;
  assign z = g5;
endmodule

module compare_le_bf16(input wire [15:0] a, input wire [15:0] b, output wire [0:0] out);
  compare_le_bf16_glue u_glue(.a0(a), .a1(b), .z(out));
endmodule
module compare_eq_bf16_glue (
  input [15:0] a0,
  input [15:0] a1,
  output [0:0] z
);
  wire [15:0] g0 = (~(|a0[14:7])) ? {a0[15], 15'b000000000000000} : a0;
  wire [15:0] g1 = (~(|a1[14:7])) ? {a1[15], 15'b000000000000000} : a1;
  (* keep *) wire [15:0] c0_a0 = g0;
  (* keep *) wire [15:0] c0_a1 = g1;
  (* keep *) wire [0:0] c0_z;
  DW_fp_cmp #(.exp_width(8), .ieee_compliance(1), .sig_width(7)) u_c0 (.a(c0_a0), .aeqb(), .agtb(), .altb(c0_z), .b(c0_a1), .status0(), .status1(), .unordered(), .z0(), .z1(), .zctr(1'b0));
  (* keep *) wire [15:0] c1_a0 = g1;
  (* keep *) wire [15:0] c1_a1 = g0;
  (* keep *) wire [0:0] c1_z;
  DW_fp_cmp #(.exp_width(8), .ieee_compliance(1), .sig_width(7)) u_c1 (.a(c1_a0), .aeqb(), .agtb(), .altb(c1_z), .b(c1_a1), .status0(), .status1(), .unordered(), .z0(), .z1(), .zctr(1'b0));
  wire [0:0] g2 = (&g0[14:7]) & (|g0[6:0]);
  wire [0:0] g3 = (&g1[14:7]) & (|g1[6:0]);
  wire [0:0] g4 = g2 | g3;
  wire [0:0] g5 = ~c0_z & ~c1_z & ~g4;
  assign z = g5;
endmodule

module compare_eq_bf16(input wire [15:0] a, input wire [15:0] b, output wire [0:0] out);
  compare_eq_bf16_glue u_glue(.a0(a), .a1(b), .z(out));
endmodule
module compare_ne_bf16_glue (
  input [15:0] a0,
  input [15:0] a1,
  output [0:0] z
);
  wire [15:0] g0 = (~(|a0[14:7])) ? {a0[15], 15'b000000000000000} : a0;
  wire [15:0] g1 = (~(|a1[14:7])) ? {a1[15], 15'b000000000000000} : a1;
  (* keep *) wire [15:0] c0_a0 = g0;
  (* keep *) wire [15:0] c0_a1 = g1;
  (* keep *) wire [0:0] c0_z;
  DW_fp_cmp #(.exp_width(8), .ieee_compliance(1), .sig_width(7)) u_c0 (.a(c0_a0), .aeqb(), .agtb(), .altb(c0_z), .b(c0_a1), .status0(), .status1(), .unordered(), .z0(), .z1(), .zctr(1'b0));
  (* keep *) wire [15:0] c1_a0 = g1;
  (* keep *) wire [15:0] c1_a1 = g0;
  (* keep *) wire [0:0] c1_z;
  DW_fp_cmp #(.exp_width(8), .ieee_compliance(1), .sig_width(7)) u_c1 (.a(c1_a0), .aeqb(), .agtb(), .altb(c1_z), .b(c1_a1), .status0(), .status1(), .unordered(), .z0(), .z1(), .zctr(1'b0));
  wire [0:0] g2 = (&g0[14:7]) & (|g0[6:0]);
  wire [0:0] g3 = (&g1[14:7]) & (|g1[6:0]);
  wire [0:0] g4 = g2 | g3;
  wire [0:0] g5 = c0_z | c1_z | g4;
  assign z = g5;
endmodule

module compare_ne_bf16(input wire [15:0] a, input wire [15:0] b, output wire [0:0] out);
  compare_ne_bf16_glue u_glue(.a0(a), .a1(b), .z(out));
endmodule
module pass16(input wire [15:0] a, output wire [15:0] out);
  assign out = a;
endmodule
