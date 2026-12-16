#pragma once

#include "platform/ps1/memory/Ps1RecordPool.hpp"
#include "psyqo/alloc.h"
#include "../../native/stream_pages.inc"

// Benchmark the platform implementation on the same heap as the baseline.
namespace experiment {
struct Heap {
    static void* Allocate(unsigned bytes) { return psyqo_malloc(bytes); }
    static void Free(void* memory) { psyqo_free(memory); }
};
using Handle = helengine::ps1::Ps1RecordHandle;
template<unsigned Words, unsigned Slots, unsigned Limit>
using Pool = helengine::ps1::Ps1RecordPool<Words, Slots, Limit, Heap>;
} // namespace experiment
