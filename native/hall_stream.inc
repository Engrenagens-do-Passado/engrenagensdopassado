// The reader's ring and decoding scratch occupy the future packet lists.
// The CD action must be closed before constructing either list in this area.
namespace hallCd {
using namespace eng_pages;
using namespace yard::room;
constexpr unsigned rows=16, stripes=384/rows, stripeBytes=192*rows*2;
constexpr unsigned prefix=32+64*8*2, metadata=prefix+128*sizeof(Patch);
constexpr unsigned soundBytes=46896;
constexpr unsigned pages=1+stripes+(soundBytes+PageBytes-1)/PageBytes;
constexpr unsigned totalBytes=metadata+stripes*stripeBytes+soundBytes;
static_assert(pages==31 && stripeBytes<=PageBytes && metadata<=PageBytes);
struct Transfer {
    unsigned ring[16384/4];
    uint8_t input[PageBytes],output[PageBytes];
};
alignas(16) uint8_t storage[sizeof(FramePair)];
static_assert(sizeof(Transfer)<=sizeof(storage));
alignas(4) uint8_t descriptors[metadata];
psyqo::CDRomDevice device;

unsigned elapsed(unsigned start){return uint16_t(COUNTERS[1].value-start);}
bool readAll(Ps1DiscStream& reader,void* out,unsigned length){
    const unsigned start=COUNTERS[1].value;
    while(!reader.Read(out,length)){
        reader.Pump();
        if(reader.Failed() || elapsed(start)>31250)return false;
    }
    return true;
}

bool load(psyqo::GPU& gpu,const Ps1EmbeddedAsset& block,unsigned offset,unsigned base){
    if(block.Length!=offset+16)return false;
    const auto* file=reinterpret_cast<const uint32_t*>(block.Data+offset);
    const unsigned length=file[1];
    if(file[0]!=0x31444348 || length<=pages*sizeof(Header) ||
       length>totalBytes+pages*sizeof(Header) || file[2]!=totalBytes)return false;
    auto* work=new(storage) Transfer;
    device.prepare();
    const unsigned before=COUNTERS[1].value;
    if(!device.resetBlocking(gpu))return false;
    Ps1DiscStream reader(device);
    const unsigned first=COUNTERS[1].value;
    if(!reader.Open(32,length,work->ring,sizeof(work->ring),2))return false;
    unsigned left=length,digest=0,decoded=0,done=0,packed=0,uploads=0;
    for(unsigned i=0;i<pages;++i){
        const unsigned audioOffset=i>stripes?(i-stripes-1)*PageBytes:0;
        const unsigned remaining=soundBytes-audioOffset;
        const unsigned required=i==0?metadata:i<=stripes?stripeBytes:
                                remaining<PageBytes?remaining:PageBytes;
        Header h{};
        if(left<sizeof(h) || !readAll(reader,&h,sizeof(h)))break;
        left-=sizeof(h);
        if(h.raw!=required || !h.packed || h.packed>h.raw || h.packed>left)break;
        auto* data=i?work->output:descriptors;
        if(!readAll(reader,h.packed<h.raw?work->input:data,h.packed))break;
        left-=h.packed;
        if(h.packed<h.raw){
            const unsigned start=COUNTERS[1].value;
            if(!expand<1>(work->input,h.packed,data,h.raw,128))break;
            decoded+=elapsed(start);
            ++packed;
        }
        if(checksum(data,h.raw,i+1)!=h.sum)break;
        digest=digest*33+h.sum;
        const unsigned start=COUNTERS[1].value;
        if(!i){
            if(data[16]!=7 || data[17] || data[18])break;
        }else if(i<=stripes){
            gpu.uploadToVRAM(reinterpret_cast<const uint16_t*>(data),
                             psyqo::Rect{576,int16_t(128+(i-1)*rows),192,rows});
        }else{
            if((!audioOffset && data[1]!=4) || (i+1==pages && data[h.raw-15]!=3))break;
            psyqo::SPU::dmaWrite(base+audioOffset,data,h.raw);
        }
        uploads+=elapsed(start);
        ++done;
    }
    const unsigned readTime=elapsed(first);
    reader.Close();
    const unsigned draining=COUNTERS[1].value;
    while(!reader.Closed()){
        reader.Pump();
        // Never recycle DMA memory on a failed device.
        check(elapsed(draining)<31250);
    }
    const bool ok=!reader.Failed() && done==pages && !left && digest==file[3] &&
                  reader.Transferred()==((length+2047u)&~2047u);
    ramsyscall_printf("ENG_STREAM ok=%u pages=%u packed=%u bytes=%u ring=%u peak=%u stops=%u dma=%u decode=%u upload=%u read=%u total=%u boot=%u sum=%u\n",
        unsigned(ok),done,packed,length,unsigned(sizeof(work->ring)),reader.PeakBytes(),
        reader.FullStops(),reader.DmaTicks(),decoded,uploads,readTime,elapsed(first),elapsed(before),digest);
    if(!ok)return false;
    yard::room::load(gpu,descriptors);
    packets=new(storage) FramePair;
    return true;
}
}
