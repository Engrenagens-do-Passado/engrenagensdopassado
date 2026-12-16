include /engine/Makefile

N64_ROM_TITLE := "Engrenagens Steps"
N64_ROM_CONTROLLER1 := n64
N64_MKDFS_ROOT := filesystem
PLATFORM := $(BUILD_DIR)/platform/n64
HOST := $(BUILD_DIR)/engrenagens.o
GAME := /game/native/n64.cpp
ifeq ($(CAMPAIGN),1)
N64_ROM_TITLE := "Engrenagens Campaign"
GAME := /game/native/n64_opening.cpp
$(HOST): CXXFLAGS += -I/out/generated -std=gnu++20
ifeq ($(FULL_CAMPAIGN),1)
$(HOST): CXXFLAGS += -DENG_N64_FULL_CAMPAIGN=1
endif
$(HOST): generated/CampaignOpening.cpp generated/CampaignPanel.cpp
$(HOST): generated/CampaignMenu.cpp generated/CampaignFlow.cpp /game/native/n64_menu.inc /game/native/menu_rows.inc
$(BUILD_DIR)/engrenagens.dfs: filesystem/menu.bin filesystem/score.wav64 $(wildcard filesystem/cue*.wav64)
$(BUILD_DIR)/engrenagens.dfs: filesystem/stage.bin filesystem/poses.bin filesystem/opening.wav64
$(HOST): /game/native/n64_play.inc /game/native/n64_pad.inc /game/native/n64_frame.inc
$(HOST): /game/native/n64_hud.inc /game/native/n64_materials.inc
$(BUILD_DIR)/engrenagens.dfs: filesystem/play.bin filesystem/hud.bin $(wildcard filesystem/play*.wav64)
$(HOST): $(wildcard /game/native/campaign_*.inc /game/native/steps_*.inc /game/native/replay_*.inc)
$(HOST): $(wildcard /game/codebase/Campaign*.cs) /game/native/obs_motion.inc /game/native/path_motion.inc
$(BUILD_DIR)/engrenagens.dfs: filesystem/EPIC.HVD filesystem/MGS.HVD
$(HOST): /engine/src/platform/n64/Nintendo64Movie.hpp /engine/src/platform/n64/Nintendo64Hvid.hpp
$(BUILD_DIR)/engrenagens.elf: $(PLATFORM)/Nintendo64Renderer.o $(PLATFORM)/Nintendo64VertexPacking.o
else
$(BUILD_DIR)/engrenagens.dfs: filesystem/steps.bin
endif

engrenagens.z64: $(BUILD_DIR)/engrenagens.dfs
$(BUILD_DIR)/engrenagens.dfs: filesystem/gears.bin filesystem/labels.bin

$(BUILD_DIR)/engrenagens.elf: $(HOST) $(PLATFORM)/Nintendo64Video.o $(PLATFORM)/Nintendo64QuadBlitGeometry.o
$(HOST): $(GAME) /game/native/n64.mk /engine/Makefile
	@mkdir -p $(dir $@)
	$(CXX) -c $(CXXFLAGS) -o $@ $(GAME)

-include $(BUILD_DIR)/*.d $(PLATFORM)/*.d
