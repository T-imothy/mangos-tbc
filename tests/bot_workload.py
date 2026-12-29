"""Compile the actual dispatcher and packet subscriptions with recording transports."""
import pathlib, re, subprocess, tempfile, sys
core=pathlib.Path(sys.argv[1])
bots=pathlib.Path(sys.argv[2])/'playerbot'
era=sys.argv[3]
def read(p):return p.read_text(encoding='utf-8-sig')
session=read(core/'src/game/Server/WorldSession.cpp')
pool=session[session.index('    class MovementBroadcastPool'):session.index('    MovementBroadcastPool& GetMovementBroadcastPool()')]
observer=read(bots/'MasterObservers.h')
packets=sorted(set(re.findall(r'\b(?:[CS]MSG|MSG)_[A-Z0-9_]+',observer)))
mgr=read(bots/'PlayerbotMgr.cpp')
ai=read(bots/'PlayerbotAI.cpp')
for direction,wire in [('Incoming','Client'),('Outgoing','Server')]:
    assert 'observer : BotObservers::'+wire in ai
    assert 'master'+direction+'PacketHandlers.AddHandler(observer.opcode, observer.name, observer.retry)' in ai
    body=mgr.split('void PlayerbotMgr::HandleMaster'+direction+'Packet(',1)[1].split('\n}',1)[0]
    assert body.index('BotObservers::Observes(BotObservers::'+wire)<body.index('sRandomPlayerbotMgr.ForEachPlayerbot')
    assert 'ai->GetMaster() != GetMaster()' in body
assert mgr.index('BotRecruitment::FollowMoltenCoreEntry')<mgr.index('BotObservers::Observes(BotObservers::Client')
assert 'case CMSG_LOGOUT_REQUEST:' in mgr
login=read(core/'src/game/Entities/CharacterHandler.cpp').split('void PlayerbotHolder::HandlePlayerBotLoginCallback',1)[1].split('\n}',1)[0]
assert login.index('lqh->Resolve')<login.index('sObjectMgr.GetPlayer(lqh->GetGuid()')<login.index('new WorldSession')
assert login.index('owner->OnBotLogin(bot)')<login.index('botSession.release()')
assert 'std::unique_ptr<PlayerbotLoginQueryHolder>' in login and 'masterSession && masterSession->GetPlayer()' in login
assert 'bot->GetGuildId() && bot->GetGuildId() ==' in login
maps=read(core/'src/game/Maps/Map.cpp')
assert 'fairTurns ? m_aiTick' in maps and 'm_lastFullTick.erase(player->GetGUIDLow())' in maps
assert 'plr->InBattleGroundQueue() || plr->InBattleGround()' in maps
formula=re.search(r'shouldUpdateBot = (\(\(phase .*?);',maps)[1].replace('plr->GetGUIDLow()', 'guid')
timers=read(bots/'RandomPlayerbotMgr.cpp').split('uint32 RandomPlayerbotMgr::SetEventValue(',1)[1].split('\n}',1)[0]
assert 'old->second.lastChangeTime == now' in timers and 'old->second.validIn == validIn' in timers
assert 'old->second.value == value' in timers and 'old->second.data == data' in timers
assert 'skipDuplicates && value && bot' in timers
code=r'''
#include <cassert>
#include <thread>
#include <chrono>
#include <algorithm>
#include <deque>
#include <cstdint>
#include <memory>
#include <vector>
#include <condition_variable>
#include <atomic>
#include <mutex>
#include <iterator>
using uint16=uint16_t;using uint32=uint32_t;using uint64=uint64_t;
#define UI64FMTD "%llu"
#define MANGOSBOT_@ERA@
enum { @PACKETS@ };
@OBSERVER@
struct Log {void outString(const char*,...){} void outPerformance(const char*,...){} } sLog;
struct Config {int GetIntDefault(const char*,int){return 0;} bool GetBoolDefault(const char*,bool){return true;}} sConfig;
struct WorldPacket {uint32 number=0; size_t wpos()const{return 32;}};
struct WorldSocket {
    std::vector<unsigned> delivered;
    bool IsClosed(){return false;}
    void SendPacket(WorldPacket const& p){
        if (p.number%13==0) std::this_thread::sleep_for(std::chrono::microseconds(50));
        delivered.push_back(p.number);
    }
};
struct MovementPacketBuffer{static bool BuildCompressed(std::vector<WorldPacket>const&,WorldPacket&){return false;}};
@POOL@
int main(){
    using namespace BotObservers;
    assert(Observes(Client,CMSG_AREATRIGGER) && Observes(Client,CMSG_LOOT_ROLL));
    assert(!Observes(Server,CMSG_AREATRIGGER) && Observes(Server,SMSG_PARTY_COMMAND_RESULT));
    assert(!Observes(Server,65535) && !Observes(Client,65535));
#ifdef MANGOSBOT_TWO
    assert(Observes(Client,CMSG_LFG_TELEPORT));
#else
    assert(!Observes(Client,CMSG_LFG_TELEPORT));
#endif
#ifdef MANGOSBOT_ZERO
    assert(!Observes(Server,MSG_RAID_READY_CHECK_FINISHED));
#else
    assert(Observes(Server,MSG_RAID_READY_CHECK_FINISHED));
#endif
    for (unsigned backgroundBotCadence : {1u,2u,15u,16u,32u})
        for(unsigned guid=1;guid<100;++guid){
            unsigned turns=0;
            for(unsigned phase=1;phase<=backgroundBotCadence;++phase)
                if (@FORMULA@) ++turns;
            assert(turns==1);
        }
    auto a=std::make_shared<WorldSocket>(), b=std::make_shared<WorldSocket>();
    {
        MovementBroadcastPool pool(1,2);
        auto push=[&](auto socket){for(unsigned i=0;i<1000;++i) pool.Queue(socket,{{i}},3);};
        std::thread x(push,a),y(push,b);x.join();y.join();
    }
    for(auto& socket:{a,b}){
        assert(socket->delivered.size()==1000);
        for(unsigned i=0;i<1000;++i)assert(socket->delivered[i]==i);
    }
}
'''
for k,value in dict(ERA=era,PACKETS=','.join(packets),OBSERVER=observer.replace('#pragma once',''),POOL=pool,FORMULA=formula).items():
    code=code.replace('@'+k+'@',value)
with tempfile.TemporaryDirectory() as td:
    path=pathlib.Path(td)
    (path/'check.cpp').write_text(code)
    subprocess.run(['cl','/nologo','/EHsc','/std:c++20','/Fe:check.exe','check.cpp'],cwd=path,check=True)
    subprocess.run([str(path/'check.exe')],cwd=path,timeout=20,check=True)
print(era,'bot workload regression checks passed')
