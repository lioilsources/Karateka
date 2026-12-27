# Builds and tests the fight simulation without Unreal.
ROOT  := ../..
SIM   := $(ROOT)/Source/Karateka/Combat/Sim
AI    := $(ROOT)/Source/Karateka/AI
BUILD := build
CXXFLAGS ?= -std=c++17 -O2 -Wall -Wextra -Wshadow -pedantic
INC   := -I$(SIM) -I$(AI)
CORE  := $(SIM)/Sim.cpp $(AI)/Bot.cpp $(AI)/Runner.cpp
HDRS  := $(wildcard $(SIM)/*.h) $(AI)/Bot.h $(AI)/Runner.h

.PHONY: all test clean

all: karateka_sim $(BUILD)/tests

karateka_sim: main.cpp $(CORE) $(HDRS)
	$(CXX) $(CXXFLAGS) $(INC) -o $@ main.cpp $(CORE)

$(BUILD)/tests: tests.cpp $(CORE) $(HDRS)
	@mkdir -p $(BUILD)
	$(CXX) $(CXXFLAGS) $(INC) -o $@ tests.cpp $(CORE)

test: all
	python3 $(ROOT)/tools/data/build_moves.py --check
	$(ROOT)/tools/check/no_ue_in_sim.sh
	./$(BUILD)/tests
	./karateka_sim --check-reach
	./karateka_sim --matches 100 --bots hard,hard --seed 1 --require-all-hits --json > $(BUILD)/hard_a.json
	./karateka_sim --matches 100 --bots hard,hard --seed 1 --json > $(BUILD)/hard_b.json
	cmp $(BUILD)/hard_a.json $(BUILD)/hard_b.json
	@head -2 $(BUILD)/hard_a.json
	@echo "sim test: OK"

clean:
	rm -rf $(BUILD) karateka_sim
