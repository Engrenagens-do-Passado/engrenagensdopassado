#pragma once
#include <stdint.h>

namespace eng_pages {
constexpr unsigned PageBytes=8192;
struct Header { uint16_t packed, raw; uint32_t sum; };
static_assert(sizeof(Header)==8);

// Flags 7 and 0..6 mean repeat and count-1 respectively. Equal lengths
// always denote raw storage. The input and output pages never overlap.
template<unsigned Width>
bool expand(const uint8_t* src, unsigned bytes, uint8_t* out, unsigned size, unsigned limit){
    static_assert(Width==1 || Width==2);
    if(!size || !bytes || bytes>size || size>PageBytes || size%Width)return false;
    if(bytes==size){__builtin_memcpy(out,src,size);return true;}
    while(bytes){
        const unsigned token=*src++;
        --bytes;
        const unsigned n=(token&127)+1;
        const unsigned written=n*Width;
        const unsigned used=(token&128)?Width:written;
        if(n>limit || used>bytes || written>size)return false;
        if(!(token&128)){
            __builtin_memcpy(out,src,written);
        }else if constexpr(Width==1){
            __builtin_memset(out,src[0],written);
        }else{
            const unsigned value=src[0]|unsigned(src[1])<<8;
            for(unsigned j=0;j<n;++j)reinterpret_cast<uint16_t*>(out)[j]=value;
        }
        src+=used;bytes-=used;out+=written;size-=written;
    }
    return !size;
}

inline unsigned checksum(const uint8_t* data,unsigned bytes,unsigned seed){
    unsigned v=seed;
    for(unsigned i=0;i<bytes;i+=4){
        unsigned x;
        __builtin_memcpy(&x,data+i,4);
        v=v*33+x;
    }
    return v;
}
} // namespace eng_pages
