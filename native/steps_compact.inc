// The 32 MiB replay is linear until handoff. Restore one page or one pose
// per tick into bytes that are no longer DMA sources. Less frequent cycles
// stay compressed with an independent pair of rows for each direction.
namespace preload {
constexpr unsigned slot=560*1024;
constexpr unsigned storedRooms=312*1024, roomPages=48;
constexpr unsigned roomBytes=roomPages*eng_pages::PageBytes;
#ifdef ENG_STREAM_MOTION
// The whole packet is needed during preload. Only the rig, joint rows,
// projected vertices and companion workspace survive into the first room.
#ifdef ENG_RETAIL_CAMPAIGN
constexpr unsigned roomOffset=slot; // textures stay packed until the last movie frame
#else
constexpr unsigned roomOffset=432*1024;
#endif
constexpr unsigned readyPages=160*1024/eng_pages::PageBytes;
#else
constexpr unsigned roomOffset=slot+storedRooms-roomBytes;
constexpr unsigned readyPages=roomPages;
#endif
constexpr unsigned tableBytes=roomPages*sizeof(uint16_t);
constexpr unsigned roomBuffer=tableBytes+eng_pages::PageBytes;
constexpr unsigned pixels=2048, pages=4*256*256/pixels;
constexpr unsigned imageBytes=pages*pixels*2, hudBytes=4+64*54*2;
constexpr unsigned roomWork=hudBytes+roomBuffer;
constexpr unsigned hudOffset=slot-4-hudBytes;
constexpr unsigned poseCount=128, cycles=7, group=5, groups=220/group;
constexpr unsigned liveRows=poseCount+cycles*2;
static_assert(20%group==0 && group>=2);
constexpr int start=handoffTick-int(pages+poseCount+roomPages)-32;
static_assert(start>0);
const uint8_t* next;
const uint8_t* poses;
const uint8_t* encoded;
uint8_t* output;
uint16_t* image;
unsigned remaining,packedBytes,words,page,index,held;
uint8_t* roomBase;
unsigned roomIndex;
Ps1Delta16 track;
const uint32_t* offsets;
int16_t* scratch;
struct Cycle {
    Ps1Delta16 reader;
    unsigned key=groups;
    unsigned last=0;
};
Cycle cache[cycles];

// Seven clips can take part in the walk/jog blend. The following keyframe
// is stored verbatim, so a pair straddling two blocks needs no third row.
void sample(unsigned clip,unsigned frame,const Pose*& a,const Pose*& b){
    const unsigned frames=clip<4?40:20;
    check(clip<cycles && frame<frames);
    const unsigned startFrame=clip<4?clip*40:160+(clip-4)*20;
    const unsigned key=(startFrame+frame)/group;
    const unsigned local=frame%group;
    auto& c=cache[clip];
    const auto* base=reinterpret_cast<const uint8_t*>(offsets);
    if(key!=c.key || local<c.last){
        const unsigned capacity=Ps1Delta16::ScratchWords(words);
        check(c.reader.Open(base+offsets[key],offsets[key+1]-offsets[key],
                            words,group,scratch+clip*capacity,capacity));
        c.key=key;
    }
    c.last=local;
    const int16_t *first,*second;
    check(c.reader.Read(local,local+1<group,first,second));
    a=reinterpret_cast<const Pose*>(first);
    if(local+1==group){
        const unsigned following=(startFrame+(frame+1)%frames)/group;
        b=reinterpret_cast<const Pose*>(base+offsets[following]);
    }else b=reinterpret_cast<const Pose*>(second);
}

void begin(const uint8_t* data,unsigned size){
#ifdef ENG_STREAM_MOTION
    check(size>=slot);
#else
    check(size>=slot+storedRooms);
#endif
    const auto& h=*reinterpret_cast<const Header*>(data);
    check(h.magic==0x3243524d && h.walking() && h.clips==7 && h.poses==poseCount+groups*group &&
          h.joints && h.joints<=64 && h.vertices && h.vertices<=600 && h.faces && h.faces<=768);
    const unsigned meshBytes=(h.vertices*sizeof(Skin)+h.faces*sizeof(Face)+3)&~3u;
    const unsigned offset=sizeof(Header)+meshBytes;
    const auto* info=data+offset;
    __builtin_memcpy(&remaining,info,4);
    __builtin_memcpy(&packedBytes,info+4,4);
    unsigned turns;
    __builtin_memcpy(&turns,info+8,4);
    words=h.joints*12;
    const unsigned room=hudOffset-offset-12;
    check(remaining && !(remaining&1) && packedBytes && !(packedBytes&3) &&
          turns>=4*(groups+1) && turns<=room && remaining<=room-turns &&
          packedBytes<=room-turns-remaining && liveRows*words*2<=room-turns);
    offsets=reinterpret_cast<const uint32_t*>(info+12);
    check(offsets[0]==4*(groups+1) && offsets[groups]==turns);
    for(unsigned i=0;i<groups;++i){
        check(offsets[i+1]<=turns && !(offsets[i+1]&3) &&
              offsets[i+1]>=offsets[i]+words*2+2*(group-1));
    }
    for(auto& c:cache){c.reader.Close();c.key=groups;}
    poses=next=info+12+turns;
    encoded=data+hudOffset-packedBytes;
    output=const_cast<uint8_t*>(poses);
    scratch=nullptr;
    check(unsigned(poses-data)+liveRows*words*2+roomWork<=roomOffset);
    roomBase=const_cast<uint8_t*>(data)+roomOffset;
    roomIndex=page=index=held=0;
    image=nullptr;
}

#ifndef ENG_STREAM_MOTION
// The room pages grow towards the end of the packet. Keep the HUD and
// length table in the dead player tail until their last use. A page that
// overlaps its own input borrows one tile here, never the next page.
void expandRoom(int tick){
    constexpr unsigned bytes=eng_pages::PageBytes;
    auto* sizes=reinterpret_cast<uint16_t*>(output+hudBytes);
    if(!roomIndex){
        const uint8_t* source=roomBase+roomBytes-storedRooms;
        check(!__builtin_memcmp(source,"RMS1",4));
        __builtin_memcpy(output,source-(slot-hudOffset),hudBytes);
        __builtin_memcpy(sizes,source+8,tableBytes);
        unsigned size=0;
        for(unsigned i=0;i<roomPages;++i){
            check(sizes[i] && sizes[i]<=bytes);
            size+=sizes[i];
        }
        check(size<=storedRooms-8-tableBytes);
        next=roomBase+roomBytes-size;
    }
    auto* dest=roomBase+roomIndex*bytes;
    const unsigned length=sizes[roomIndex];
    auto* source=next;
    next+=length;
    check(dest+bytes<=next && next<=roomBase+roomBytes);
    if(dest+bytes>source){
        auto* temp=output+hudBytes+tableBytes;
        __builtin_memcpy(temp,source,length);
        source=temp;
    }
    check(eng_pages::expand<1>(source,length,dest,bytes,128));
    if(++roomIndex==roomPages){
        check(next==roomBase+roomBytes && roomBase[16]==6 &&
              !__builtin_memcmp(roomBase,"S01A",4) && !__builtin_memcmp(roomBase+160*1024,"S01A",4) &&
              !__builtin_memcmp(roomBase+320*1024,"DOM1",4));
        ramsyscall_printf("ENG_ROOMS tick=%d pages=%u slot=%u raw=%u scratch=%u\n",
                          tick,roomPages,storedRooms,roomBytes,roomWork);
    }
}

#endif

#ifdef ENG_RETAIL_CAMPAIGN
// After the final cinematic fence, unpack straight to VRAM through a single
// page of the retired movie. The 512 KiB skin never has a RAM-sized copy.
void upload(psyqo::GPU& gpu,uint8_t* scratchPage){
    image=reinterpret_cast<uint16_t*>(scratchPage);
    constexpr unsigned lines=pixels/256;
    for(;page<pages;++page){
        check(Ps1Indexed16::Decode(next,remaining,image,pixels));
        const unsigned tile=page*lines/256;
        gpu.uploadToVRAM(image,psyqo::Rect{int16_t(tile&1?768:320),
            int16_t((tile/2)*256+page*lines%256),256,lines});
    }
}
#endif

// Queue() has synchronously copied this prefix to the SPU. Never write to
// a future packet even when voices or ordering tables consume extra ticks.
void advance(int tick,uint8_t* available,unsigned bytes){
    if(tick<start || roomIndex==readyPages)return;
    if(index==poseCount){
#ifndef ENG_STREAM_MOTION
        expandRoom(tick);
#endif
        return;
    }
#ifdef ENG_RETAIL_CAMPAIGN
    check(page==pages && image && bytes>=8192);
    constexpr unsigned poseOffset=0;
#else
    constexpr unsigned poseOffset=imageBytes;
    if(page<pages){
        const unsigned need=(page+1)*pixels*2;
        if(need>bytes)return;
        if(!page)image=reinterpret_cast<uint16_t*>(available);
        check(reinterpret_cast<uint8_t*>(image)==available);
        check(Ps1Indexed16::Decode(next,remaining,image+page*pixels,pixels));
        ++page;
        held=need;
        return;
    }
#endif
    if(!index){
        check(!remaining && next<=encoded);
        const unsigned capacity=Ps1Delta16::ScratchWords(words);
        if(poseOffset+capacity*2>bytes)return;
        auto* rows=reinterpret_cast<int16_t*>(available+poseOffset);
        check(track.Open(encoded,packedBytes,words,poseCount,rows,capacity));
        held=poseOffset+capacity*2;
    }
    const int16_t *pose,*other;
    check(track.Read(index,false,pose,other));
    // Texture pages precede the right-aligned track. Keep even the final
    // partial row of unread input out of the destination range.
    check(output+words*2<=track.FirstUnread());
    __builtin_memcpy(output,pose,words*2);
    output+=words*2;
    if(++index==poseCount){
        track.Close();
        check(output==poses+poseCount*words*2);
        scratch=reinterpret_cast<int16_t*>(output);
        output+=cycles*Ps1Delta16::ScratchWords(words)*2;
#ifdef ENG_STREAM_MOTION
        // The next CD transfer starts inside the old MRC2 upload. Protect the
        // HUD before giving that part of the slot to the first room.
        __builtin_memcpy(output,roomBase-roomOffset+hudOffset,hudBytes);
#endif
        held=poseOffset;
        ramsyscall_printf("ENG_PRELOAD tick=%d pages=%u poses=%u packed=%u bytes=%u queued=%u turns=%u cache=%u\n",
                          tick,page,index,packedBytes,poseCount*words*2,bytes,offsets[groups],cycles*words*4);
    }
}

void release(){
    check(page==pages && index==poseCount && image && roomIndex==readyPages);
#ifndef ENG_RETAIL_CAMPAIGN
    check(held==imageBytes);
#endif
    roomBase=nullptr;
    image=nullptr;
    held=0;
    encoded=next=nullptr;
    // Output now points at the first unused byte after the sampling rows.
}
} // namespace preload
