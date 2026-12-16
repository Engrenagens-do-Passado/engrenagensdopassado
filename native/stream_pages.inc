#pragma once
#include "platform/ps1/modules/Ps1StreamPages.hpp"

// Existing tour and resident packages use the same page codec as the
// asynchronous reader. Only the order and lifetime of the pages are game data.
namespace eng_pages {
using Pages=helengine::ps1::Ps1StreamPages;
constexpr unsigned PageBytes=Pages::PageBytes;
using Header=Pages::Header;
template<unsigned Width>
bool expand(const uint8_t* src,unsigned bytes,uint8_t* out,unsigned size,unsigned limit){
    return Pages::Expand<Width>(src,bytes,out,size,limit);
}
inline unsigned checksum(const uint8_t* data,unsigned bytes,unsigned seed){
    return Pages::Checksum(data,bytes,seed);
}
} // namespace eng_pages
