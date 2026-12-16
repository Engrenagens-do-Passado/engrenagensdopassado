#include "platform/dreamcast/DreamcastVideo.hpp"
#include "platform/dreamcast/DreamcastSoundEffects.hpp"
#include "platform/dreamcast/DreamcastRuntimeTexture.hpp"
#include <kos/timer.h>
#include <cstdio>
#include <cstring>
#include "dc_rules.inc"

extern const Bundle bundle asm("dc_bundle");
asm(".section .rodata\n.balign 32\ndc_bundle:\n.incbin \"/out/bastiao.bin\"\n.text\n");

// Flycast reads these game counters alongside Helengine's diagnostic snapshot.
extern "C" {
    volatile uint32_t bastiao_dc[12]{};
}

struct Display final : IAuthoredFrameSink {
    DreamcastRasterRenderer renderer;
    bool present(const GeometryFrame& geometry,const AuthoredOverlayFrame& overlay,
                 const ColorRgba& clear) noexcept override {
        return renderer.renderFrame(geometry,overlay,clear);
    }
};

int play(Display& display) {
    const bool ready=authorized(bundle);
    alignas(32) static uint8_t pixels[sizeof(bundle.atlas)];
    std::memcpy(pixels,bundle.atlas,sizeof(pixels));
    if(ready) {
        for(int i=0;i<1024;i++) {
            const int v=std::min(15,bundle.cover[i]&31);
            const uint16_t argb=0xf000 | v*0x111;
            std::memcpy(pixels+16+2*(64+i%32+i/32*128),&argb,2);
        }
    }
    DreamcastTexture texture;
    texture.load("Bastiao",pixels,sizeof(pixels));
    prepareScene(bundle.parts,texture.spriteTexture());
    DreamcastSoundEffects<10> sounds;
    if(ready && !sounds.load(&bundle.cues[0][0],7168,11025)) return 3;
    DcControls controls;
    BastiaoTicks ticks;
    auto previous=timer_ns_gettime64();
    unsigned frames=0, cues=0;
    while(true) {
        auto now=timer_ns_gettime64();
        renderer_detail::setDiagnosticFrameInterval(now-previous);
        const unsigned elapsed=std::min<uint64_t>((now-previous)/1000,100000);
        previous=now;
        const auto pad=ready?captureGamepad(0):DreamcastGamepad{};
        if(ready) {
            const auto input=controls.read(sim,pad);
            ticks.update(sim,elapsed,pad.connected,input,[&](int cue){
                if(sounds.play(cue-1,174)) ++cues;
            });
        }
        const auto status=draw(display,ready,pad.connected);
        if(status!=AuthoredFrameStatus::Ok) {
            std::printf("Bastiao: %s\n",authoredFrameStatusName(status));
            bastiao_dc[0]=0xffff0000u|unsigned(status);
            return 4;
        }
        bastiao_dc[1]=ready;
        bastiao_dc[2]=sim.Mode;
        bastiao_dc[3]=sim.Time;
        bastiao_dc[4]=sim.Turn;
        bastiao_dc[5]=sim.Side;
        bastiao_dc[6]=cues;
        bastiao_dc[7]=frame.summary().triangleCount;
        bastiao_dc[8]=frame.summary().glyphCount;
        bastiao_dc[9]=pad.connected;
        bastiao_dc[10]=sim.Pz;
        bastiao_dc[11]=display.renderer.diagnostics().availableVramBytes;
        bastiao_dc[0]=++frames;
    }
}

int main() {
    renderer_detail::resetDiagnosticSnapshot();
    DreamcastVideo video;
    VideoState mode{};
    if(!video.initialize({},mode)) return 1;
    Display display;
    RendererConfig config{};
    config.disableCulling=true; // The shared arena already emits the camera-facing sides.
    if(!display.renderer.initialize(mode,config)) return 2;
    int result=play(display);
    display.renderer.shutdown();
    video.shutdown();
    return result;
}
