override SOURCES := src/campaign.cpp src/platform/gamecube/GameCubeApplication.cpp \
    src/platform/gamecube/GameCubeDiscReader.cpp src/platform/gamecube/GameCubeDiscFileSystem.cpp \
    src/platform/gamecube/GameCubeNativeTextureLayout.cpp
include Makefile
$(BUILD_DIR)/campaign.o: /game/native/gc_campaign.cpp
	@mkdir -p $(dir $@)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) -c $< -o $@
