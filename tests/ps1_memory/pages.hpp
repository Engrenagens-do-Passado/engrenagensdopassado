#pragma once

#include <stdint.h>
#include "psyqo/alloc.h"
#include "../../native/stream_pages.inc"

// Experiment only. The game itself doesn't pay for any of this code or data.
// Trivial records, no constructors, all slots have the same size. A live
// reference must be resolved again after release or an explicit trim.
namespace experiment {
struct Handle { unsigned index, generation; };
template<unsigned Words, unsigned Slots, unsigned Limit> class Pool {
    static_assert(Words && Slots && Limit);
    struct Slot { unsigned data[Words]; unsigned generation; };
    struct Page {
        unsigned free, used, next;
        Slot slots[Slots];
    };
    Page* pages[Limit]{};
    unsigned available=Limit, serial=0, allocated=0;
    bool grow(){
        unsigned i=0;
        while(i<Limit && pages[i])++i;
        if(i==Limit)return false;
        auto* page=static_cast<Page*>(psyqo_malloc(sizeof(Page)));
        if(!page)return false;
        page->used=page->free=0;
        page->next=available;
        for(unsigned n=0;n<Slots;++n){
            page->slots[n].generation=0;
            page->slots[n].data[0]=n+1;
        }
        pages[i]=page;
        available=i;
        ++allocated;
        return true;
    }
public:
    Pool()=default;
    Pool(const Pool&)=delete;
    Pool& operator=(const Pool&)=delete;
    ~Pool(){for(auto* p:pages)if(p)psyqo_free(p);}
    unsigned reserved()const{return allocated*sizeof(Page);}
    unsigned* create(Handle& out){
        if(serial==0xffffffffu || (available==Limit && !grow()))return nullptr;
        const unsigned index=available;
        auto* p=pages[index];
        const unsigned n=p->free;
        auto& slot=p->slots[n];
        p->free=slot.data[0];
        if(++p->used==Slots)available=p->next;
        slot.generation=++serial;
        out={index*Slots+n,serial};
        return slot.data;
    }
    unsigned* resolve(Handle h)const{
        if(h.index>=Limit*Slots || !h.generation)return nullptr;
        auto* p=pages[h.index/Slots];
        if(!p)return nullptr;
        auto& slot=p->slots[h.index%Slots];
        return slot.generation==h.generation?slot.data:nullptr;
    }
    bool release(Handle h){
        if(!resolve(h))return false;
        auto* p=pages[h.index/Slots];
        auto& slot=p->slots[h.index%Slots];
        if(p->used--==Slots){p->next=available;available=h.index/Slots;}
        slot.generation=0;
        slot.data[0]=p->free;
        p->free=h.index%Slots;
        return true;
    }
    // Call outside the hot path. No live record is moved.
    void trim(){
        available=Limit;
        for(unsigned i=Limit;i--;){
            auto* p=pages[i];
            if(!p)continue;
            if(!p->used){psyqo_free(p);pages[i]=nullptr;--allocated;}
            else if(p->used<Slots){p->next=available;available=i;}
        }
    }
};

} // namespace experiment
