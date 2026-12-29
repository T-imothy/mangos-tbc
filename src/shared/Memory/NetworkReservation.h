#pragma once

#include "Memory/MemoryLedger.h"
#include <atomic>
#include <cstddef>
#include <utility>

namespace ManTech
{
// The connection lock protects both batches. The global total is shared
// between connections. No heap allocation or extra lock per packet.
class NetworkReservation
{
    inline static std::atomic<std::size_t> total{0};
    std::size_t bytes = 0;
    std::size_t packets = 0;

    static std::size_t charge(std::size_t length) { return length < 128 ? 128 : length; }
    void release(std::size_t cost, std::size_t count) noexcept
    {
        bytes -= cost;
        packets -= count;
        MemoryLedger::Remove(MemoryKind::Network, cost, count);
        total.fetch_sub(cost, std::memory_order_relaxed);
    }

public:
    NetworkReservation() = default;
    NetworkReservation(NetworkReservation const&) = delete;
    NetworkReservation& operator=(NetworkReservation const&) = delete;
    ~NetworkReservation() { clear(); }

    bool reserve(std::size_t length, NetworkReservation const& writing, std::size_t limit, std::size_t global) noexcept
    {
        auto const cost = charge(length);
        if (cost > limit || writing.bytes > limit - cost || bytes > limit - cost - writing.bytes || cost > global)
            return false;
        auto used = total.load(std::memory_order_relaxed);
        do
        {
            if (used > global - cost)
                return false;
        }
        while (!total.compare_exchange_weak(used, used + cost, std::memory_order_relaxed));
        bytes += cost;
        ++packets;
        MemoryLedger::Add(MemoryKind::Network, cost);
        return true;
    }

    void release_one(std::size_t length) noexcept { release(charge(length), 1); }
    void clear() noexcept { if (packets) release(bytes, packets); }
    void take(NetworkReservation& queued) noexcept
    {
        clear();
        bytes = std::exchange(queued.bytes, 0);
        packets = std::exchange(queued.packets, 0);
    }
};
}
