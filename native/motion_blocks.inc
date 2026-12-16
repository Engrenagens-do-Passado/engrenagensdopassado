// Count rows that could have been sampled before this tick. Odd ticks
// consume the right sample a tick before its first non-interpolated use.
unsigned rowsBefore(const movie::Actor& a,unsigned tick){
    if(!a.step || tick<=a.first)return 0;
    const unsigned n=(tick-a.first)/2+1;
    return n<a.frames?n:a.frames;
}

bool bindMotion(unsigned index){
    const uint8_t* block=motion+(index&1)*window;
    unsigned left=lengths[index&1]-44;
    const auto* p=block+44;
    const unsigned tick=index*interval;
    for(unsigned i=0;i<11;++i){
        unsigned bytes;
        __builtin_memcpy(&bytes,block+i*4,4);
        if((bytes&3) || bytes>left)return false;
        const auto* a=movie::actors[i];
        if(!a){
            if(bytes)return false;
            continue;
        }
        const unsigned first=rowsBefore(*a,tick);
        const unsigned rows=rowsBefore(*a,tick+interval)-first;
        if(!rows){
            if(bytes)return false;
            continue;
        }
        const unsigned words=a->joints*12;
        auto& track=movie::tracks[i];
        if(!first){
            if(!track.Open(p,bytes,words,rows,movie::trackRows[i],Ps1Delta16::ScratchWords(words)))return false;
        }else if(!track.Continue(p,bytes,first,rows))return false;
        p+=bytes;
        left-=bytes;
    }
    return !left;
}
