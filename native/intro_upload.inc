// CIN3 puts immediately consumed images at the end in reverse order. The
// input slot is writable, but neither it nor the glyph data can be used as
// a DMA destination until the previous synchronous transfer has returned.
constexpr unsigned tileBytes=eng_pages::PageBytes;
static_assert(tileBytes==256*32);
void uploadTiles(const Actor& a,unsigned& top,unsigned floor){
    check(top>=floor+4);
    unsigned bytes;
    __builtin_memcpy(&bytes,pool.base+top-4,4);
    check(!(bytes&3) && bytes>=512+16+4 && bytes<=top-floor);
    const auto* end=pool.base+top-4;
    top-=bytes;
    const auto* p=pool.base+top;
    // The font is in VRAM. Keep its first 8 KiB as a reusable DMA page.
    // Track caches grow downward from the other end of the font.
    auto* tile=pool.base+header->size;
    check(pool.capacity-header->size>=tileBytes);
    device->uploadToVRAM(reinterpret_cast<const uint16_t*>(p),psyqo::Rect{320,a.page,256,1});
    p+=512;
    for(int y=0;y<240;y+=32){
        check(end-p>=2);
        const unsigned packed=p[0]|unsigned(p[1])<<8;
        p+=2;
        const int lines=y==224?16:32;
        check(packed<=unsigned(end-p) && eng_pages::expand<1>(p,packed,tile,256*lines,128));
        device->uploadToVRAM(reinterpret_cast<const uint16_t*>(tile),
            psyqo::Rect{pageX[a.page],int16_t((a.page<4?16:256)+y),128,int16_t(lines)});
        p+=packed;
    }
    check(end-p<4);
    while(p<end)check(*p++==0);
    metrics::sceneVram+=textureBytes;
}
