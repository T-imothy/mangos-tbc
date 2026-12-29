#include <cm/net/Connection.h>
#include <boost/asio.hpp>
#include <cstdlib>
#include <iostream>

#define CHECK(x) do { if (!(x)) { std::cerr << __LINE__ << ": " #x " failed\n"; std::abort(); } } while (false)

namespace asio = boost::asio;
using Tcp = asio::ip::tcp;
using Connection = cm::net::Connection;
using ManTech::MemoryKind;
using ManTech::MemoryLedger;

struct Pair
{
    asio::io_context io;
    Tcp::acceptor acceptor{io,{asio::ip::address_v4::loopback(),0}};
    Tcp::socket client{io};
    std::shared_ptr<Connection> server;
    explicit Pair(std::size_t global = 256U << 20)
    {
        client.connect(acceptor.local_endpoint());
        cm::net::Options opts;
        opts.max_waiting = 8U << 20;
        opts.global_waiting = global;
        server = std::make_shared<Connection>(Connection::Socket(acceptor.accept()), opts);
    }
    bool send(std::string const& data)
    {
        return server->send({reinterpret_cast<std::uint8_t const*>(data.data()),data.size()});
    }
};

int main()
{
    {
        Pair pair;
        std::string expected,received(200,'\0');
        for (int i=0;i<100;++i)
        {
            std::string message=std::to_string(i/10)+std::to_string(i%10);
            expected+=message;
            CHECK(pair.send(message));
            message.assign(2,'X');
        }
        CHECK(MemoryLedger::Read(MemoryKind::Network).bytes==12800);
        bool read=false;
        asio::async_read(pair.client,asio::buffer(received),[&](auto error,std::size_t bytes){CHECK(!error && bytes==200);read=true;});
        pair.io.run_for(std::chrono::seconds(3));
        CHECK(read && received==expected && pair.server->waiting()==0);
        CHECK(MemoryLedger::Read(MemoryKind::Network).bytes==0);
    }
    {
        Pair pair;
        std::weak_ptr<Connection> weak=pair.server;
        CHECK(pair.send("a"));
        for(int i=0;i<10;++i) CHECK(pair.send("b"));
        pair.server->close();
        CHECK(!pair.send("late"));
        pair.server.reset();
        pair.io.run_for(std::chrono::seconds(3));
        CHECK(weak.expired());
    }
    CHECK(MemoryLedger::Read(MemoryKind::Network).bytes==0);
    {
        Pair pair;
        CHECK(!pair.send(std::string(9*1024*1024,'x')));
        CHECK(!pair.server->is_open() && !pair.server->waiting());
    }
    {
        Pair a(256),b(256);
        CHECK(a.send("a") && b.send("b"));
        CHECK(!b.send("too many"));
        CHECK(a.server->is_open() && !b.server->is_open());
        CHECK(a.send("recovered"));
    }
    CHECK(MemoryLedger::Read(MemoryKind::Network).bytes==0);
    {
        Pair pair;
        try { pair.server->send(64,[](auto){throw 1;}); CHECK(false); } catch (int) {}
        CHECK(!pair.server->waiting());
        CHECK(MemoryLedger::Read(MemoryKind::Network).bytes==0);
    }
    std::cout << "cm_base ordered delivery, owned payloads, closure and shared budget tests passed\n";
}
