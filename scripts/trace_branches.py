#!/usr/bin/env python3
"""Extract the committed conditional-branch sequence (PC, taken) of a RISC-V Linux user program using QEMU single-step logging.
usage: trace_branches.py out.trace.gz max_branches prog.elf [program args...]
Method: qemu-riscv64 -d exec -singlestep logs one 'Trace' line (= one instruction) with its PC. A conditional branch at PC p of length L is TAKEN
iff the next executed PC != p+L. Branch instructions are found by disassembling the ELF (riscv64-linux-gnu-objdump)."""
import sys, os, re, subprocess, gzip, tempfile
out, maxbr, elf, args = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4:]
BR = {'beq','bne','blt','bge','bltu','bgeu','beqz','bnez','blez','bgez','bltz','bgtz','ble','bgt','bleu','bgtu','c.beqz','c.bnez'}
brlen = {}
dis = subprocess.run(['riscv64-linux-gnu-objdump', '-d', elf], capture_output=True, text=True).stdout
for ln in dis.splitlines():
    m = re.match(r'\s*([0-9a-f]+):\s+([0-9a-f]+)\s+(\S+)', ln)
    if m and m.group(3) in BR: brlen[int(m.group(1), 16)] = len(m.group(2)) // 2
fifo = os.path.join(tempfile.mkdtemp(), 'q.log'); os.mkfifo(fifo)
q = subprocess.Popen(['qemu-riscv64', '-d', 'exec', '-singlestep', '-D', fifo, elf] + args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
prev = None; n_instr = 0; seq = []
pat = re.compile(r'\[[0-9a-f]+/([0-9a-f]+)/')
with open(fifo) as f:
    for line in f:
        m = pat.search(line)
        if not m: continue
        pc = int(m.group(1), 16); n_instr += 1
        if prev is not None and prev in brlen:
            seq.append((prev, 1 if pc != prev + brlen[prev] else 0))
            if len(seq) >= maxbr: break
        prev = pc
q.kill(); q.wait()
with gzip.open(out, 'wt') as g:
    g.write(f'# elf={os.path.basename(elf)} args={" ".join(args)} instr_traced={n_instr} static_branches_in_binary={len(brlen)}\n')
    for pc, t in seq: g.write(f'{pc:x} {t}\n')
sb = len({p for p, _ in seq})
print(f'{os.path.basename(out)}: instr={n_instr} cond_branches={len(seq)} distinct_static_branches={sb} taken_rate={sum(t for _, t in seq)/max(1,len(seq)):.3f}')
