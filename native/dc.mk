# Keep the SH-4 flags, dependency tracking and KOS link rule in helengine-dc.
override TARGET := Engrenagens
override SOURCES := src/engrenagens.cpp $(addprefix src/platform/dreamcast/Dreamcast,\
    Video.cpp RasterRenderer.cpp GeometryPipeline.cpp RoundedRectGeometry.cpp \
    OverlayValidation.cpp AuthoredTransform.cpp AuthoredFrame.cpp InputBackend.cpp \
    RuntimeTexture.cpp TextureFormat.cpp)
include Makefile

GAME_SOURCE := $(if $(filter 1,$(FULL_REPLAY)),dc_replay,dc)
GAME_DATA := $(if $(filter 1,$(FULL_REPLAY)),replay,bastiao)
ifeq ($(DC_CAMPAIGN),1)
GAME_SOURCE := dc_campaign
GAME_DATA := campaign
endif
$(OBJ_ROOT)/engrenagens.o: /game/native/$(GAME_SOURCE).cpp $(BUILD_ROOT)/$(GAME_DATA).bin
	@mkdir -p "$(dir $@)"
	kos-c++ $(CXXFLAGS) $(CPPFLAGS) -MMD -MP -MF "$(@:.o=.d)" -MT "$@" -c $< -o $@

.PHONY: game verify-game replay
replay: all
	sh-elf-objcopy --strip-debug $(ELF) $(BUILD_ROOT)/Engrenagens.replay.elf

verify-game:
	$(HOST_CXX) -std=c++20 -O2 -Wall -Wextra -Werror -Isrc /game/tests/dc_controls.cpp \
	    $(addprefix src/platform/dreamcast/Dreamcast,AuthoredFrame.cpp AuthoredTransform.cpp GeometryPipeline.cpp OverlayValidation.cpp) \
	    -o $(BUILD_ROOT)/dc_controls
	$(BUILD_ROOT)/dc_controls $(BUILD_ROOT)/bastiao.bin

game: all verify-game
	sh-elf-readelf -h $(ELF)
	sh-elf-size $(ELF)
	sh-elf-objcopy --strip-debug $(ELF) $(BUILD_ROOT)/Engrenagens.runtime.elf
