// Build with the Helengine N64 input stubs. No game assets are required.
#include <cassert>
#include <cstdio>
#include "platform/n64/Nintendo64Controllers.hpp"
#include "../native/campaign_replay.inc"
#include "../native/n64_pad.inc"
namespace r=campaignReplay;

template<typename Timeline> bool voices(){
    if constexpr(requires(Timeline t) { t.VoiceCue(); }){
        for(int branch=1;branch<=2;++branch){
            Timeline t{};
            int mask=0;
            for(int i=0;i<540;++i){
                t.Tick(i==315?(branch==1?32:16):0,false,i==2);
                int id=t.VoiceCue();
                if(id<0)continue;
                if(id>4 || (mask&(1<<id)))return false;
                mask|=1<<id;
            }
            if(mask!=(branch==1?7:25))return false;
        }
        return true;
    }
    return false;
}

int main(){
    assert(voices<Engrenagens::CampaignTimeline>());
    joypad_inputs_t input{};
    assert(n64Pad(input).sample().keys==0);
    input.stick_x=-80;input.stick_y=76;
    input.btn.c_up=input.btn.c_right=true;
    auto sticks=n64Pad(input).sample().sticks;
    assert(sticks.lx==-127 && sticks.ly>110 && sticks.rx==127 && sticks.ry==127);
    r::menu.swap=1;r::menu.invert=1;
    sticks=n64Pad(input).sample().sticks;
    assert(sticks.lx==127 && sticks.ly==127 && sticks.rx==-127 && sticks.ry< -110);
    r::menu.swap=0;r::menu.invert=0;
    input={};
    input.stick_x=8;input.stick_y=-8;
    assert(!n64Pad(input).x && !n64Pad(input).y);
    input.btn.a=input.btn.b=input.btn.l=input.btn.z=input.btn.r=true;
    input.btn.d_up=input.btn.d_down=true;
    assert(n64Pad(input).sample().keys==251);
    input={};input.btn.z=true;
    assert(n64Pad(input).sample().keys==32);
    input={};input.btn.r=true;
    assert(n64Pad(input).sample().keys==16);
    input={};input.btn.d_up=true;
    assert(n64Pad(input).sample().keys==128);
    input={};input.btn.d_down=true;
    assert(n64Pad(input).sample().keys==64);
    r::begin();
    r::motion.RecordedPassage=false;
    r::Controller player;
    auto initial=r::motion.Z;
    input={};input.stick_y=80;
    for(int frame=0;frame<10;++frame)assert(player.tick(n64Pad(input)));
    assert(r::motion.Z>initial);
    input.btn.start=true;
    assert(!player.tick(n64Pad(input)) && !player.tick(n64Pad(input)));
    input.btn.start=false;
    assert(!player.tick(n64Pad(input)));
    input.btn.start=true;
    assert(player.tick(n64Pad(input)));
    puts("PASS: N64 axes, actions, live motion and Start edges");
}
