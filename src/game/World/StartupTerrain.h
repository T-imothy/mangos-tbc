#ifndef MANTECH_STARTUP_TERRAIN_H
#define MANTECH_STARTUP_TERRAIN_H

#include <algorithm>
#include <array>
#include <atomic>
#include <cstdint>
#include <mutex>
#include <condition_variable>
#include <deque>
#include <cstdio>
#include <filesystem>
#include <string>
#include <thread>
#include <vector>

namespace ManTech
{
    // Read-only hints for the filesystem cache. No map, grid, AI or database
    // objects leave the world thread. The regular loaders still validate files.
    class StartupTerrain
    {
    public:
        StartupTerrain(std::string const& root, int count, int budgetMiB)
        {
            if (count <= 0 || budgetMiB <= 0 || root.empty())
                return;
            try
            {
                remaining = uint64_t(std::min(budgetMiB, 3072)) << 20;
                for (int i = 0; i < std::min(count, 4); ++i)
                    workers.emplace_back([this] { consume(); });
                producer = std::thread([this, root] { enumerate(root); });
            }
            catch (...) { stop(); } // Optional optimization, including on thread exhaustion.
        }

        ~StartupTerrain() { stop(); }

        void stop()
        {
            {
                std::lock_guard<std::mutex> guard(lock);
                stopping.store(true);
            }
            ready.notify_all();
            if (producer.joinable())
                producer.join();
            for (auto& w : workers)
                if (w.joinable())
                    w.join();
        }

        unsigned files() const { return completed.load(); }
        unsigned mib() const { return unsigned(bytes.load() >> 20); }
        unsigned failures() const { return errors.load(); }

    private:
        using Path = std::filesystem::path;
        // Separate producer keeps even directory scans off the startup path.
        // Bound queued paths as well as in-flight reads, including on slow disks.
        std::atomic<bool> stopping{false};
        std::atomic<bool> finished{false};
        std::atomic<unsigned> completed{0}, errors{0};
        std::atomic<uint64_t> bytes{0};
        uint64_t remaining = 0;
        std::mutex lock;
        std::condition_variable ready;
        std::deque<Path> paths;
        std::thread producer;
        std::vector<std::thread> workers;

        void enumerate(std::string const& root) noexcept
        {
            try
            {
                for (auto folder : {"maps", "vmaps", "mmaps"})
                {
                    if (stopping || !remaining)
                        break;
                    Path dir = Path(root) / folder;
                    std::error_code ec;
                    std::filesystem::directory_iterator it(dir, ec), end;
                    for (; !ec && it != end && !stopping && remaining; it.increment(ec))
                    {
                        auto const& p = it->path();
                        auto ext = p.extension();
                        if (ext != ".map" && ext != ".vmtile" && ext != ".vmtree" &&
                            ext != ".vmo" && ext != ".mmtile")
                            continue;
                        if (ext != ".vmo")
                        {
                            auto id = p.filename().string().substr(0, 3);
                            if (id != "000" && id != "001" && id != "530" && id != "571")
                                continue;
                        }
                        std::error_code stat;
                        if (!std::filesystem::is_regular_file(it->symlink_status(stat)))
                            continue;
                        auto size = it->file_size(stat);
                        if (stat || size == 0 || size > remaining || size > (16u << 20))
                            continue;
                        std::unique_lock<std::mutex> guard(lock);
                        ready.wait(guard, [this]{return stopping || paths.size() < 256;});
                        if (stopping)
                            break;
                        remaining -= size;
                        paths.push_back(p);
                        guard.unlock();
                        ready.notify_all();
                    }
                }
            }
            catch (...) { ++errors; }
            {
                std::lock_guard<std::mutex> guard(lock);
                finished = true;
            }
            ready.notify_all();
        }

        void consume() noexcept
        {
            try
            {
                std::array<unsigned char, 65536> buf;
                for (;;)
                {
                    std::unique_lock<std::mutex> guard(lock);
                    ready.wait(guard, [this]{return stopping || finished || !paths.empty();});
                    if (stopping || paths.empty())
                        break;
                    Path p = std::move(paths.front());
                    paths.pop_front();
                    guard.unlock();
                    ready.notify_all();
#ifdef _WIN32
                    FILE* f = _wfopen(p.c_str(), L"rb");
#else
                    FILE* f = std::fopen(p.c_str(), "rb");
#endif
                    if (!f)
                    {
                        ++errors;
                        continue;
                    }
                    size_t n = 0;
                    while (!stopping && n < (16u << 20))
                    {
                        auto got = std::fread(buf.data(), 1, buf.size(), f);
                        n += got;
                        if (got < buf.size())
                            break;
                    }
                    if (std::ferror(f))
                        ++errors;
                    else if (!stopping)
                        ++completed;
                    std::fclose(f);
                    bytes += n;
                }
            }
            catch (...) { ++errors; }
        }
    };
}
#endif
