# Keep the GameCube host's normal flags, link rules and DOL conversion.
override SOURCES := src/replay.cpp src/platform/gamecube/GameCubeApplication.cpp
include Makefile
$(BUILD_DIR)/replay.o: /game/native/gc_replay.cpp /out/replay.bin
	@mkdir -p $(dir $@)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) -c $< -o $@
