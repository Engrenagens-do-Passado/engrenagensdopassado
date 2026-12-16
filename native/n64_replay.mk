include /engine/Makefile
N64_ROM_TITLE := "Engrenagens Replay"
N64_MKDFS_ROOT := filesystem
PORT := $(BUILD_DIR)/platform/n64
engrenagens.z64: $(BUILD_DIR)/engrenagens.dfs
$(BUILD_DIR)/engrenagens.dfs: filesystem/gears.bin filesystem/replay.bin filesystem/stage.bin filesystem/motion.bin filesystem/font.bin
$(BUILD_DIR)/engrenagens.elf: $(BUILD_DIR)/replay.o $(PORT)/Nintendo64Renderer.o $(PORT)/Nintendo64Video.o $(PORT)/Nintendo64QuadBlitGeometry.o
$(BUILD_DIR)/replay.o: /game/native/n64_replay.cpp /game/native/n64_replay.mk /engine/Makefile \
    $(wildcard /game/native/*.inc /game/codebase/Campaign*.cs) /game/codebase/Walk.cs /game/codebase/Siege.cs
	@mkdir -p $(dir $@)
	$(CXX) -c $(CXXFLAGS) -o $@ $<
-include $(BUILD_DIR)/*.d $(PORT)/*.d
