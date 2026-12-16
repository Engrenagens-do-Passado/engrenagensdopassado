// Log-only R3000A diagnostic, run in the private 8+24 MiB Linux machine.
#include "platform/ps1/Ps1Video.hpp"
#include "platform/ps1/modules/Ps1DiscStream.hpp"
#include "common/hardware/counters.h"
#include "common/syscalls/syscalls.h"
#include "psyqo/application.hh"
#include "psyqo/scene.hh"
#include "pages.hpp"

using namespace helengine::ps1;
using namespace experiment;
using namespace eng_pages;
namespace {
volatile unsigned& status=*reinterpret_cast<volatile unsigned*>(0x81fffffcu);
[[noreturn]] void fail(unsigned line){
    ramsyscall_printf("MEM_FAIL line=%u\n",line);
    status=0xfafafafa;
    for(;;)asm volatile("nop");
}
#define REQUIRE(test) do{if(!(test))fail(__LINE__);}while(0)

unsigned raw(){asm volatile("":::"memory");return COUNTERS[1].value;}
unsigned diff(unsigned t){return uint16_t(raw()-t);}
constexpr unsigned Objects=200, Words=16, Batches=50;
using Records=Pool<Words,32,8>;
volatile unsigned witness;

void checkPool(){
    Records pool;
    Handle refs[256]{},other{};
    pool.SetBudgetBytes(Records::PageBytes-1);
    REQUIRE(!pool.Create(other));
    pool.SetBudgetBytes(Records::MaximumBytes);
    for(unsigned i=0;i<256;++i){
        auto* p=pool.Create(refs[i]);
        REQUIRE(p);p[0]=i;
    }
    REQUIRE(!pool.Create(other));
    REQUIRE(!pool.Resolve({256,1}) && !pool.Release({0,0}));
    const unsigned high=pool.ReservedBytes();
    for(unsigned i=0;i<256;++i)if(i%64!=1)REQUIRE(pool.Release(refs[i]));
    pool.Trim();
    REQUIRE(pool.ReservedBytes()*2==high && !pool.Resolve(refs[63]));
    for(unsigned i=1;i<256;i+=64)REQUIRE(pool.Resolve(refs[i])[0]==i);
    for(unsigned i=1;i<256;i+=64)REQUIRE(pool.Release(refs[i]));
    pool.Trim();
    REQUIRE(!pool.ReservedBytes());
    REQUIRE(pool.Create(other) && !pool.Release(refs[0]));
    REQUIRE(pool.Release(other) && !pool.Release(other));
    pool.Trim();
    REQUIRE(!pool.ReservedBytes());
    ramsyscall_printf("MEM_CHECK limit=256 full=%u live=4 trimmed=%u final=%u stale=ok\n",
                      high,high/2,pool.ReservedBytes());
}

template<unsigned Slots>
void liveChanges(){
    // Keep the same ceiling and workload. Report the control table separately
    // from heap pages and from the handles used by the test driver.
    static_assert(256%Slots==0);
    Pool<Words,Slots,256/Slots> pool;
    Handle h[Objects]{};
    const auto boot=raw();
    const auto* first=pool.Create(h[0]);
    REQUIRE(first);
    const unsigned small=pool.ReservedBytes();
    for(unsigned i=1;i<Objects;++i)REQUIRE(pool.Create(h[i]));
    const unsigned cold=diff(boot);
    REQUIRE(first==pool.Resolve(h[0]));
    const unsigned high=pool.ReservedBytes();
    unsigned deleted=0,created=0,j=0;
    // 1,000 updates replacing 50 objects each while another 150 stay live.
    for(unsigned batch=0;batch<1000;++batch){
        const unsigned initial=j;
        unsigned t=raw();
        for(unsigned k=0;k<50;++k){
            REQUIRE(pool.Release(h[j]));
            j+=73;if(j>=Objects)j-=Objects;
        }
        deleted+=diff(t);
        j=initial;
        t=raw();
        for(unsigned k=0;k<50;++k){
            auto* p=pool.Create(h[j]);
            REQUIRE(p);p[0]=j;p[Words-1]=batch;
            j+=73;if(j>=Objects)j-=Objects;
        }
        created+=diff(t);
        REQUIRE(pool.ReservedBytes()==high);
        if(batch>=3 && (batch&31)==31){
            for(unsigned i=0;i<Objects;++i){
                auto* p=pool.Resolve(h[i]);
                REQUIRE(p && p[0]==i && batch-p[Words-1]<4);
            }
        }
    }
    const auto stale=h[1];
    for(unsigned i=1;i<Objects;++i)REQUIRE(pool.Release(h[i]));
    auto* last=pool.Resolve(h[0]);
    const auto trimStart=raw();
    pool.Trim();
    const unsigned trim=diff(trimStart);
    REQUIRE(last && last==pool.Resolve(h[0]) && pool.ReservedBytes()==small);
    REQUIRE(!pool.Release(stale) && !pool.Resolve(stale));
    // A trimmed page can be used again. No handle from the former
    // allocation may resolve, even if the heap returns the same address.
    for(unsigned i=1;i<Objects;++i)REQUIRE(pool.Create(h[i]));
    REQUIRE(pool.ReservedBytes()==high && !pool.Resolve(stale) && last==pool.Resolve(h[0]));
    for(unsigned i=1;i<Objects;++i)REQUIRE(pool.Release(h[i]));
    REQUIRE(pool.Release(h[0]));
    pool.Trim();
    REQUIRE(!pool.ReservedBytes());
    ramsyscall_printf("MEM_PAGE slots=%u updates=1000 replaced=50 kept=150 create=%u free=%u one=%u high=%u shrunk=%u final=%u metadata=%u cold=%u trim=%u\n",
                      Slots,created,deleted,small,high,small,pool.ReservedBytes(),unsigned(sizeof(pool)),cold,trim);
    if constexpr(Slots==32)
        ramsyscall_printf("MEM_LIVE updates=1000 replaced=50 kept=150 create=%u free=%u one=%u high=%u shrunk=%u final=%u metadata=%u\n",
                          created,deleted,small,high,small,pool.ReservedBytes(),unsigned(sizeof(pool)));
}

// A single trim can be shorter than one HSync. Repeat the complete
// grow/release/trim cycle to measure that path at the same counter resolution.
template<unsigned Slots>
void pageCycles(){
    using Storage=Pool<Words,Slots,256/Slots>;
    Storage pool;
    Handle h[Objects]{};
    unsigned cold=0,trim=0;
    constexpr unsigned rounds=128;
    for(unsigned round=0;round<rounds;++round){
        unsigned t=raw();
        for(unsigned i=0;i<Objects;++i){
            auto* p=pool.Create(h[i]);
            REQUIRE(p);p[0]=i;p[Words-1]=round;
        }
        cold+=diff(t);
        for(unsigned i=1;i<Objects;++i)REQUIRE(pool.Release(h[i]));
        t=raw();
        pool.Trim();
        trim+=diff(t);
        REQUIRE(pool.ReservedBytes()==Storage::PageBytes);
        auto* p=pool.Resolve(h[0]);
        REQUIRE(p && p[Words-1]==round && pool.Release(h[0]));
        pool.Trim();
        REQUIRE(!pool.ReservedBytes());
    }
    ramsyscall_printf("MEM_CYCLE slots=%u rounds=%u count=%u cold=%u trim=%u\n",
                      Slots,rounds,Objects,cold,trim);
}

template<bool Pooled>
void churn(unsigned stride){
    Records pool;
    unsigned* ptr[Objects];
    Handle refs[Objects];
    unsigned alloc=0,free=0,allocMax=0,freeMax=0,verify=0,first=0;
    for(unsigned batch=0;batch<=Batches;++batch){
        unsigned start=raw();
        for(unsigned i=0;i<Objects;++i){
            unsigned* p;
            if constexpr(Pooled)p=pool.Create(refs[i]);
            else p=static_cast<unsigned*>(psyqo_malloc(Words*4));
            REQUIRE(p);
            ptr[i]=p;
            p[0]=i;p[Words-1]=batch;
        }
        const unsigned createTime=diff(start);
        if(!batch)first=createTime;
        for(unsigned i=0;i<Objects;++i){
            if constexpr(Pooled)REQUIRE(pool.Resolve(refs[i])==ptr[i]);
            REQUIRE(ptr[i][0]==i && ptr[i][Words-1]==batch);
            verify+=ptr[i][0]+ptr[i][Words-1];
        }
        unsigned j=0;
        start=raw();
        for(unsigned i=0;i<Objects;++i){
            if constexpr(Pooled)REQUIRE(pool.Release(refs[j]));
            else psyqo_free(ptr[j]);
            j+=stride;if(j>=Objects)j-=Objects;
        }
        const unsigned freeTime=diff(start);
        if(batch){
            alloc+=createTime;free+=freeTime;
            if(createTime>allocMax)allocMax=createTime;
            if(freeTime>freeMax)freeMax=freeTime;
        }
    }
    witness=verify;
    const unsigned kept=pool.ReservedBytes(),start=raw();
    pool.Trim();
    const unsigned trim=diff(start);
    REQUIRE(!pool.ReservedBytes());
    ramsyscall_printf("MEM_CHURN pool=%u stride=%u batches=%u count=%u size=%u first=%u create=%u free=%u max_create=%u max_free=%u retained=%u trim=%u final=%u sum=%u\n",
        unsigned(Pooled),stride,Batches,Objects,Words*4,first,alloc,free,allocMax,freeMax,kept,trim,pool.ReservedBytes(),verify);
}

struct Case {
    unsigned lba,bytes,output,width,limit,ring,sum;
};
struct Manifest { unsigned magic,count; Case cases[32]; };
static_assert(sizeof(Manifest)<=2048 && sizeof(Case)==28);
psyqo::CDRomDevice drive;
Ps1DiscStream stream(drive);
alignas(4) uint8_t manifest[2048],input[PageBytes];
auto* const decoded=reinterpret_cast<uint8_t*>(0x80800000u);
unsigned timeTicks=0,lastRaw=0;
unsigned now(){
    const unsigned t=raw();timeTicks+=uint16_t(t-lastRaw);lastRaw=t;
    return timeTicks;
}
void readExact(void* dst,unsigned bytes){
    const unsigned start=now();
    while(!stream.Read(dst,bytes)){
        stream.Pump();
        REQUIRE(!stream.Failed() && now()-start<31250);
    }
}
void closeDisc(){
    stream.Close();
    const unsigned start=now();
    while(!stream.Closed()){
        stream.Pump();
        REQUIRE(now()-start<31250);
    }
    REQUIRE(!stream.Failed() && !stream.WorkspaceBytes());
}
void rejectInvalid(){
    const uint8_t fake[]={0x9f,0x44,0xff,0x55,0x12};
    REQUIRE(!expand<1>(fake,2,decoded,31,32)); // writes 32
    REQUIRE(!expand<1>(fake,2,decoded,33,32)); // ends before declared output
    REQUIRE(!expand<2>(fake,2,decoded,64,32)); // incomplete 16-bit value
    REQUIRE(!expand<1>(fake+2,2,decoded,128,32));
    REQUIRE(!expand<1>(fake+4,1,decoded,19,32));
    REQUIRE(!expand<1>(fake,0,decoded,19,32));
    REQUIRE(expand<1>(fake,2,decoded,32,32) && decoded[31]==0x44);
    REQUIRE(expand<1>(fake+2,2,decoded,128,128) && decoded[127]==0x55);
}

bool restorePose(const Header& h,unsigned limit){
    if(h.packed<=2)return false;
    const unsigned stride=input[0]|(unsigned(input[1])<<8);
    const unsigned words=h.raw/2;
    auto* temp=decoded+PageBytes; // CPU-only, no DMA to this address
    if(!stride || stride>=words || !expand<1>(input+2,h.packed-2,temp,h.raw,limit))return false;
    auto* out=reinterpret_cast<uint16_t*>(decoded);
    for(unsigned i=0;i<words;++i){
        const unsigned code=temp[i]|unsigned(temp[i+words])<<8;
        const unsigned delta=(code>>1)^(0u-(code&1));
        const unsigned prev=i<stride?0:out[i-stride];
        out[i]=uint16_t(prev+delta);
    }
    return true;
}

void readCase(const Case& c,unsigned id){
    REQUIRE(c.output && c.output<=36*1024*1024 && c.bytes && c.bytes<=37*1024*1024);
    REQUIRE(c.ring>=16384 && c.ring<=65536 && !(c.ring&(c.ring-1)));
    REQUIRE(c.width>=1 && c.width<=3 && (c.limit==32 || c.limit==128));
    auto* ring=static_cast<unsigned*>(psyqo_malloc(c.ring));
    REQUIRE(ring && reinterpret_cast<uintptr_t>(ring)+c.ring<=0x80800000u);
    unsigned consumed=0,produced=0,pages=0,compressed=0,compute=0,verify=0,maxDecode=0,first=0,sum=0;
    unsigned start=now();
    REQUIRE(stream.Open(c.lba,c.bytes,ring,c.ring,2));
    while(produced<c.output){
        Header h{};
        REQUIRE(c.bytes-consumed>=sizeof(h));
        readExact(&h,sizeof(h));
        consumed+=sizeof(h);
        const bool folded=(h.packed&0x8000)!=0;
        h.packed&=0x7fff;
        REQUIRE(!folded || (c.width==3 && h.packed<h.raw));
        REQUIRE(h.packed && h.packed<=h.raw && h.packed<=c.bytes-consumed &&
                h.raw<=PageBytes && !(h.raw&3) && h.raw<=c.output-produced);
        const bool packed=h.packed<h.raw;
        readExact(packed?input:decoded,h.packed);
        if(!pages)first=now()-start;
        consumed+=h.packed;
        if(packed){
            const unsigned t=now();
            const bool ok=folded?restorePose(h,c.limit):
                          c.width==2?expand<2>(input,h.packed,decoded,h.raw,c.limit)
                                    :expand<1>(input,h.packed,decoded,h.raw,c.limit);
            const unsigned cost=now()-t;
            REQUIRE(ok);
            compute+=cost;++compressed;
            if(cost>maxDecode)maxDecode=cost;
        }
        const unsigned v=now();
        REQUIRE(checksum(decoded,h.raw,pages+1)==h.sum);
        verify+=now()-v;
        sum=sum*33+h.sum;
        ++pages;produced+=h.raw;
    }
    const unsigned readTime=now()-start;
    REQUIRE(sum==c.sum && consumed==c.bytes && produced==c.output);
    REQUIRE(stream.Transferred()==((c.bytes+2047)&~2047u));
    closeDisc();
    const unsigned total=now()-start;
    psyqo_free(ring);
    ramsyscall_printf("MEM_STREAM id=%u bytes=%u output=%u pages=%u packed=%u ring=%u peak=%u stops=%u gap=%u dma=%u first=%u read=%u total=%u decode=%u worst=%u check=%u sum=%u\n",
        id,c.bytes,produced,pages,compressed,c.ring,stream.PeakBytes(),stream.FullStops(),stream.WorstGap(),
        stream.DmaTicks(),first,readTime,total,compute,maxDecode,verify,sum);
}

class Diagnostic final: public psyqo::Scene {
    void frame() override {
        if(status==0x66554433)return;
        ramsyscall_printf("MEM_BEGIN units=hsync page=%u\n",PageBytes);
        checkPool();
        liveChanges<8>();
        liveChanges<16>();
        liveChanges<32>();
        liveChanges<64>();
        liveChanges<128>();
        pageCycles<8>();
        pageCycles<16>();
        pageCycles<32>();
        pageCycles<64>();
        pageCycles<128>();
        for(unsigned stride:{1u,73u}){churn<false>(stride);churn<true>(stride);}
        rejectInvalid();
        ramsyscall_printf("MEM_CODEC bounds=ok\n");
        REQUIRE(drive.resetBlocking(gpu()));
        REQUIRE(stream.Open(24,2048,reinterpret_cast<unsigned*>(input),4096,2));
        readExact(manifest,sizeof(manifest));
        closeDisc();
        const auto& config=*reinterpret_cast<const Manifest*>(manifest);
        REQUIRE(config.magic==0x314d454d && config.count && config.count<=32);
        for(unsigned i=0;i<config.count;++i)readCase(config.cases[i],i);
        ramsyscall_printf("MEM_END cases=%u\n",config.count);
        status=0x66554433;
    }
} scene;
class App final:public psyqo::Application {
    void prepare()override{Ps1Video::Initialize(gpu());drive.prepare();}
    void start()override{}
    void createScene()override{status=0;pushScene(&scene);}
};
}
int main(){static App app;return app.run();}
