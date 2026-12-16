// Dedicated stress build. While the normal replay owns the SPU and GPU,
// stream an additional file into a bounded window and cycle 128 records per
// page. Keep this workload out of all shipping and comparison executables.
namespace loadTest {
constexpr unsigned size=5*1024*1024, bytes=8192, batch=128, chunks=size/bytes;
constexpr unsigned ring=64*1024;
static_assert(ring%bytes==0);
static_assert(batch*64==bytes);
movie::ScenePool memory{};
struct Storage {
    static void* Allocate(unsigned n){return memory.take(n);}
    static void Free(void* p);
};
using Records=helengine::ps1::Ps1RecordPool<16,32,4,Storage>;
using Handle=helengine::ps1::Ps1RecordHandle;
void Storage::Free(void* p){memory.pop(p,Records::PageBytes);}
constexpr unsigned total=ring+sizeof(Handle)*batch+sizeof(Records)+Records::MaximumBytes;
static_assert(!(total&3) && total<anchor);
Records* records=nullptr;
Handle* ids=nullptr;
unsigned startedAt=0,firstTick=0,received=0,digest=0,witness=0,firstQueued=0;
unsigned insertUs=0,deleteUs=0,peakInsert=0,peakDelete=0,peakBatch=0;
bool done=false;

void open(){
    // Reserve the top of the released opening. The audio queue may add
    // storage to its bottom during this test without moving any live record.
    auto& pool=movie::pool;
    if(!cd.Closed() || pool.capacity-pool.used<total){fail(20);return;}
    pool.capacity-=total;
    metrics::reusableBytes-=total;
    memory={pool.base+pool.capacity,0,total};
    auto* buffer=static_cast<unsigned*>(memory.take(ring));
    ids=static_cast<Handle*>(memory.take(sizeof(Handle)*batch));
    records=new(memory.take(sizeof(Records))) Records;
    if(!cd.Open(sector,size,buffer,ring,2)){fail(21);return;}
    startedAt=movie::device->getFrameCount();
    firstTick=replayTick;
    firstQueued=stepsAudio::queued;
    ramsyscall_printf("ENG_LOAD_BEGIN tick=%u lba=%u ring=%u reserved=%u queued=%u\n",
        firstTick,sector,ring,total,firstQueued);
}

bool consume(const uint8_t* input){
    const unsigned start=metrics::now();
    const auto* words=reinterpret_cast<const unsigned*>(input);
    for(unsigned i=0;i<batch;++i){
        if(!records->CreateCopy(ids[i],words+16*i))return false;
    }
    const unsigned built=metrics::now();
    if(memory.used!=total || records->ReservedBytes()!=Records::MaximumBytes)return false;
    // A nonsequential read followed by a nonsequential release exercises
    // both free lists. Check a previously issued handle after each batch.
    for(unsigned i=0;i<batch;++i){
        const unsigned key=(i*17)&(batch-1);
        const unsigned* row=records->Resolve(ids[key]);
        if(!row || (!key && row[0]!=received))return false;
        witness=witness*33u+row[0];
    }
    digest=digest*33u+Ps1StreamPages::Checksum(input,bytes,received+1);
    const unsigned releasing=metrics::now();
    for(unsigned i=0;i<batch;++i)if(!records->Release(ids[(i*7)&(batch-1)]))return false;
    const unsigned end=metrics::now();
    if(records->Resolve(ids[0]))return false;
    insertUs+=built-start;
    deleteUs+=end-releasing;
    if(peakInsert<built-start)peakInsert=built-start;
    if(peakDelete<end-releasing)peakDelete=end-releasing;
    if(peakBatch<end-start)peakBatch=end-start;
    ++received;
    return true;
}

void tick(){
    if(done)return;
    if(!records){open();return;}
    cd.Pump();
    if(cd.Failed() || movie::device->getFrameCount()-startedAt>2100){fail(22);return;}
    if(received<chunks){
        for(unsigned i=0;i<2 && received<chunks && cd.Available()>=bytes;++i){
            if(!received){
                // Rejected input stays pinned and can be consumed again.
                bool seen=false;
                if(cd.ReadContiguous(0,consume) ||
                   cd.ReadContiguous(bytes,[&](const uint8_t*){seen=true;return false;}) ||
                   !seen || cd.Available()<bytes){fail(27);return;}
            }
            if(!cd.ReadContiguous(bytes,consume)){fail(23);return;}
        }
        if(received==chunks)cd.Close();
    }
    if(!cd.Closed())return;
    if(cd.Transferred()!=size || cd.WorkspaceBytes() || received!=chunks){fail(24);return;}
    records->SetBudgetBytes(0);
    records->Trim();
    if(records->ReservedBytes() || memory.used!=total-Records::MaximumBytes){fail(25);return;}
    records->~Records();
    records=nullptr;
    auto& pool=movie::pool;
    if(pool.base+pool.capacity!=memory.base){fail(26);return;}
    pool.capacity+=total;
    metrics::reusableBytes+=total;
    memory={};
    ids=nullptr;
    done=true;
    ramsyscall_printf("ENG_LOAD_END tick=%u fields=%u bytes=%u pages=%u digest=%u witness=%u queued=%u returned=%u dma=%u peak=%u stops=%u gap=%u\n",
        replayTick,movie::device->getFrameCount()-startedAt,cd.Transferred(),received,digest,witness,
        stepsAudio::queued,total,cd.DmaTicks(),cd.PeakBytes(),cd.FullStops(),cd.WorstGap());
    ramsyscall_printf("ENG_LOAD_RECORDS batch=%u created=%u released=%u build_us=%u release_us=%u worst_build=%u worst_release=%u worst_batch=%u live=0\n",
        batch,batch*received,batch*received,insertUs,deleteUs,peakInsert,peakDelete,peakBatch);
}
} // namespace loadTest
