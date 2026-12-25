# make            nes-midi.bin (US NES CPU with its own crystal)
# make CPU_HZ=... nes-midi.bin for another clock, e.g. 1666666.667 for a 20 MHz can in X1
# make test       build, then run everything in software (see test/README.md)
CPU_HZ ?= 1789772.727
A4_HZ  ?= 440
B := build

nes-midi.bin: src/main.s src/board.cfg src/gen_tables.py FORCE
	@mkdir -p $(B)
	python3 src/gen_tables.py $(CPU_HZ) $(A4_HZ) > $(B)/tables.inc
	ca65 -g -I $(B) -l $(B)/main.lst -o $(B)/main.o src/main.s
	ld65 -C src/board.cfg -m $(B)/main.map -Ln $(B)/main.lbl -o $@ $(B)/main.o
	python3 src/add_sum.py $@

test: nes-midi.bin
	test/run.sh $(CPU_HZ)

clean:
	rm -rf $(B)
FORCE:
.PHONY: test clean FORCE
