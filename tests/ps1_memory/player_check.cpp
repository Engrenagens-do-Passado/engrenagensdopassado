// Exercise the same in-place loader and blend code as the PS1. The verified
// launcher supplies both slots on stdin. Neither slot is saved as a fixture.
#include "platform/ps1/animation/Ps1Delta16.hpp"
#include "platform/ps1/rendering/Ps1Indexed16.hpp"
#include "../../native/stream_pages.inc"
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

using helengine::ps1::Ps1Delta16;
using helengine::ps1::Ps1Indexed16;
constexpr int handoffTick=1643;
void check(bool valid){if(!valid)std::abort();}
void ramsyscall_printf(const char*,...){}
int blend(int a,int b,int w){return a+(((b-a)*w+128)>>8);}
int sn(int){return 0;}

// Vary every input the two pose samplers see, including signed pitch,
// diagonals and all crossfades. The wave is common to both paths.
struct Motion {
    int Phase,Idle,Weight,Forward,Back,Left,Right,JogWeight,RoadieWeight;
    int RaiseWeight,Pitch,Flash;
    int Wave(int phase)const{return ((phase&32767)>>4)-1024;}
} motion;
namespace direct {
#include "../../native/steps_rig.inc"
#include "../../native/steps_pose.inc"
}
namespace packed {
#include "../../native/steps_rig.inc"
#define ENG_PACKED_PLAYER 1
#include "../../native/steps_compact.inc"
#include "../../native/steps_pose.inc"
#undef ENG_PACKED_PLAYER
}

static void compareMotion(){
    const auto* original=direct::locomotionPose();
    const auto* restored=packed::locomotionPose();
    check(!std::memcmp(original,restored,direct::header->joints*sizeof(direct::Pose)));
}

int main(){
#ifdef _WIN32
    _setmode(_fileno(stdin),_O_BINARY);
#endif
    namespace p=packed::preload;
    constexpr unsigned canary=64;
    std::vector<uint8_t> raw(1024*1024),slot(p::slot+p::storedRooms),staging(p::imageBytes+2*64*24+canary,0xae);
    std::vector<uint8_t> rooms(p::roomBytes);
    check(std::fread(raw.data(),1,raw.size(),stdin)==raw.size());
    check(std::fread(rooms.data(),1,rooms.size(),stdin)==rooms.size());
    check(std::fread(slot.data(),1,slot.size(),stdin)==slot.size());
    check(std::getchar()==EOF);
    p::begin(slot.data(),slot.size());
    direct::header=reinterpret_cast<const direct::Header*>(raw.data());
    packed::header=reinterpret_cast<const packed::Header*>(slot.data());
    const auto& rig=*direct::header;
    const unsigned mesh=rig.vertices*20+rig.faces*14;
    const unsigned stride=rig.joints*24;
    check(!std::memcmp(slot.data()+4,raw.data()+4,28));
    check(!std::memcmp(slot.data()+32,raw.data()+32+p::imageBytes,mesh));
    const auto* motionBytes=raw.data()+32+p::imageBytes+mesh;
    const unsigned hud=(32+p::imageBytes+mesh+stride*348+3)&~3u;
    check(!std::memcmp(slot.data()+p::hudOffset,raw.data()+hud,p::hudBytes));

    // Stall on a one-byte shortage before every DMA-safe page. A short
    // prefix must not advance the reader or change any future audio byte.
    p::advance(p::start-1,staging.data(),p::imageBytes);
    check(!p::page && !p::held);
    for(unsigned page=0;page<p::pages;++page){
        unsigned need=(page+1)*p::pixels*2;
        p::advance(p::start+page,staging.data(),need-1);
        check(p::page==page && p::held==need-p::pixels*2);
        p::advance(p::start+page,staging.data(),need);
        check(p::page==page+1 && p::held==need);
        check(std::all_of(staging.begin()+need,staging.end(),[](auto c){return c==0xae;}));
    }
    const unsigned available=p::imageBytes+2*stride;
    p::advance(p::start+p::pages,staging.data(),available-1);
    check(!p::index && p::held==p::imageBytes);
    for(int tick=p::start+p::pages;tick<handoffTick;++tick)
        p::advance(tick,staging.data(),available);
    check(!std::memcmp(p::image,raw.data()+32,p::imageBytes));
    check(std::all_of(staging.begin()+available,staging.end(),[](auto c){return c==0xae;}));
    check(!std::memcmp(slot.data()+p::roomOffset,rooms.data(),rooms.size()));
    check(!std::memcmp(p::output,raw.data()+hud,p::hudBytes));
    p::release();
    check(!p::held && !p::image && p::output+p::roomWork<=slot.data()+p::roomOffset);
    // Reuse both formerly occupied areas immediately. Any stale reader
    // will now produce a different pose.
    std::fill(staging.begin(),staging.end(),0x55);
    std::fill(p::output,slot.data()+slot.size(),0x77);
    direct::animation=reinterpret_cast<const direct::Pose*>(motionBytes);
    packed::animation=reinterpret_cast<const packed::Pose*>(p::poses);
    const uint8_t* next=p::poses;
    for(unsigned f=0;f<348;++f){
        if((f>=50 && f<210) || (f>=246 && f<306))continue;
        check(!std::memcmp(next,motionBytes+f*stride,stride));
        next+=stride;
    }
    check(next==reinterpret_cast<const uint8_t*>(p::scratch));
    for(unsigned clip=0;clip<7;++clip){
        const unsigned count=clip<4?40:20;
        const unsigned start=clip<4?50+clip*40:246+(clip-4)*20;
        for(unsigned n=0;n<3*count;++n){
            const unsigned frame=(n<count?n:n<2*count?2*count-1-n:n*17)%count;
            const packed::Pose *a,*b;
            p::sample(clip,frame,a,b);
            check(!std::memcmp(a,motionBytes+(start+frame)*stride,stride));
            check(!std::memcmp(b,motionBytes+(start+(frame+1)%count)*stride,stride));
        }
    }
    unsigned blends=0;
    for(int phase=0;phase<40*256;phase+=31){
        for(int n=0;n<16;++n){
            const int x=n%4, w=(phase+n)%3==0?163:256;
            const int axial=(n&4)?w/2:w;
            motion={phase,(phase+n)%50,w,x&1?axial:0,x&1?0:axial,x&2?w-axial:0,x&2?0:w-axial,
                    n%3==0?0:n%3==1?256:97,n&8?153:0,(phase+n)%5?0:137,phase-5000,n&1};
            compareMotion();
            ++blends;
        }
        motion.RoadieWeight=256;
        motion.RaiseWeight=0;
        compareMotion();
        motion.Weight=0;
        compareMotion();
        motion.RaiseWeight=256;
        compareMotion();
        blends+=3;
    }
    std::printf("PLAYER_OK pixels=%u poses=348 pairs=660 blends=%u\n",p::imageBytes/2,blends);
}
