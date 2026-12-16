// Diagnostic only. Measure actual motion data after the handoff uploads,
// with the wall-clock soundtrack disabled. Only the fixed-cadence build includes it.
void benchmarkCycles(){
    using namespace walk::preload;
    for(unsigned mode=0;mode<3;++mode){
        unsigned us=0,longest=0,count=0,checksum=2166136261u;
        for(unsigned clip=0;clip<cycles;++clip){
            const unsigned frames=clip<4?40:20;
            cache[clip].key=groups;
            for(unsigned i=0;i<frames;++i){
                const unsigned frame=mode==0?i:mode==1?(i*17)%frames:i;
                if(mode==2)cache[clip].key=groups;
                const walk::Pose *a,*b;
                const unsigned t=unsigned(metrics::now());
                sample(clip,frame,a,b);
                const unsigned elapsed=unsigned(metrics::now())-t;
                if(elapsed>longest)longest=elapsed;
                us+=elapsed;
                ++count;
                const auto* p=reinterpret_cast<const uint16_t*>(a);
                const auto* q=reinterpret_cast<const uint16_t*>(b);
                for(unsigned j=0;j<words;++j){
                    checksum=(checksum^p[j])*16777619u;
                    checksum=(checksum^q[j])*16777619u;
                }
            }
        }
        ramsyscall_printf("ENG_CYCLE_BENCH mode=%u group=%u count=%u total_us=%u max_us=%u hash=%u\n",
            mode,group,count,us,longest,checksum);
    }
    for(auto& entry:cache){entry.reader.Close();entry.key=groups;}
}
