"""Exercise actual cache mutation, broadcast delivery and expansion guard code."""
from pathlib import Path
import subprocess, sys, tempfile
core, bots = map(Path, sys.argv[1:3])
era = sys.argv[3]
def load(p):
    return p.read_text(encoding='utf-8-sig')
def part(text, start, end):
    i = text.index(start)
    return text[i:text.index(end,i+len(start))]
ctx = load(bots/'playerbot/strategy/NamedObjectContext.h')
maps = load(core/'src/game/Maps/Map.cpp')
manager = load(bots/'playerbot/RandomPlayerbotMgr.cpp')
assert 'BOT_DIAGNOSTIC_COST' in manager
assert 'for (' not in part(ctx,'size_t GetEstimatedCreatedBytes() const','    private:')
code = r'''
#include <cassert>
#include <map>
#include <mutex>
#include <string>
#include <thread>
#include <vector>
#include <set>
#include <cstdint>
#include <algorithm>
#include <string_view>
using uint32=uint32_t;
struct PlayerbotAI {};
struct Value { void Update(){} void Reset(){} };
template<class T> struct NamedObjectFactory {
    T* Create(std::string_view s, PlayerbotAI*) {return s=="absent" ? nullptr : new T;}
};
''' + part(ctx,'template <class T>\n    class NamedObjectContext :','template <class T> class NamedObjectContextList') + r'''
struct TestCache : NamedObjectContext<Value> {
    size_t Exact() const {
        size_t total=0;
        for(auto const& x : created)
            total += sizeof(x)+3*sizeof(void*)+x.first.capacity()+1+(x.second?sizeof(Value):0);
        return total;
    }
};
enum {SMSG_PLAY_OBJECT_SOUND=42};
struct WorldObject {};
struct WorldPacket {int opcode;int GetOpcode()const{return opcode;}};
struct Session {bool connected;bool HasClientSocket()const{return connected;}};
struct Player {
    Session* s;uint32 location;int calls=0,sent=0;
    Session* GetSession(){return s;}
    uint32 GetZoneId(){++calls;return location;}
    uint32 GetAreaId(){++calls;return location;}
    void SendDirectMessage(WorldPacket const&){++sent;}
};
struct Ref {Player* p;Player* getSource()const{return p;}};
struct Map {
    std::vector<Ref> players;
    const auto& GetPlayers()const{return players;}
    void MessageMapBroadcastZone(WorldObject const*,WorldPacket const&,uint32);
    void MessageMapBroadcastArea(WorldObject const*,WorldPacket const&,uint32);
};
''' + part(maps,'void Map::MessageMapBroadcastZone','\n}\n') + '\n}\n' + part(maps,'void Map::MessageMapBroadcastArea','\n}\n') + r'''
}
void Common(){
    TestCache cache;
    auto check=[&]{assert(cache.Exact()==cache.GetEstimatedCreatedBytes());};
    check();
    assert(!cache.Create("absent",nullptr));check();
    auto populate=[&]{for(int i=0;i<500;i++)cache.Create("long qualified key "+std::to_string(i),nullptr);};
    std::thread a(populate), b(populate);a.join();b.join();check();
    assert(cache.GetCreatedCount()==500);
    cache.Create("x",nullptr);check();
    cache.Erase("absent");cache.Erase("x");check();
    assert(cache.EraseIf([](auto& k,auto*){return k.ends_with("1");})==50);check();
    cache.Clear();check();cache.Create("after clear",nullptr);check();
    Session live{true},bot{false};
    Player human{&live,2}, other{&live,3}, idle{&bot,2}, detached{nullptr,2};
    Map map{{{&human},{&other},{&idle},{&detached}}};
    map.MessageMapBroadcastArea(nullptr,{42},2);
    map.MessageMapBroadcastZone(nullptr,{42},2);
    assert(human.sent==2&&other.sent==0&&idle.calls==0&&detached.calls==0);
    map.MessageMapBroadcastArea(nullptr,{4},2);
    map.MessageMapBroadcastZone(nullptr,{4},2);
    assert(human.sent==4&&other.sent==0&&idle.sent==2&&detached.sent==2);
}
'''
if era=='TWO':
    scripts=load(core/'src/game/DBScripts/ScriptMgr.cpp')
    guard=part(scripts,'if (buddy && ((Creature*)buddy)->IsAlive()', '\n            }\n            else')
    world=load(core/'src/game/AI/ScriptDevAI/scripts/eastern_kingdoms/world_eastern_kingdoms.cpp')
    event=part(world,'if (Creature* creature = GetSingleCreatureFromStorage(NPC_SHORT_JOHN_MITHRIL))','\n        }')
    code+=r'''
#include <utility>
enum {SCRIPT_COMMAND_TERMINATE_SCRIPT=31, WAYPOINT_MOTION_TYPE=2, NPC_SHORT_JOHN_MITHRIL=14508};
struct Script {
    int command=31, id=1686710,searchRadiusOrGuid=161588;
    bool dead=false;
    bool IsDeadOrDespawnedBuddy(){return dead;}
};
struct Creature {
    bool alive=true;int moves=0;
    bool IsAlive(){return alive;} int GetEntry(){return 16867;}
    Creature* GetMotionMaster(){return this;}
    int GetCurrentMovementGeneratorType(){return moves?2:0;}
    void MoveWaypoint(){++moves;}
};
struct Log{void outError(const char*,...){}} sLog;
std::pair<bool,bool> probe(Creature* buddy,Script* m_script){
    const char* m_table="";
''' + guard + r'''
    return {true,buddy!=nullptr};
}
void Extra(){
    Creature actor;Script s;
    assert(probe(&actor,&s).second);
    actor.alive=false;
    assert(!probe(&actor,&s).second);
    assert(!probe(nullptr,&s).second);
    s.dead=true;assert(probe(&actor,&s).second);
    actor.alive=true;assert(!probe(&actor,&s).second);
    s.command=37;assert(!probe(&actor,&s).first);
    auto GetSingleCreatureFromStorage=[&](int){return &actor;};
    for(int i=0;i<2;++i){
''' + event + r'''
    }
    assert(actor.moves==1);
}
'''
elif era=='ONE':
    t=load(bots/'playerbot/strategy/actions/LfgActions.cpp')
    preflight=part(t,'    bool const queued = bot->GetSession()->m_lfgInfo.queued;','#endif')
    body=part(t,'    uint32 zoneLFG = 0;', '    // set comment')
    assert body.count('if (probe) return true;')>=8
    assert 'dungeon->name[0] == areaEntry->area_name[0]' not in body
    assert 'retryAfter = time(nullptr) + 15;' in t
    handler=load(core/'src/game/LFG/LFGHandler.cpp')
    assert 'else if (_group->IsFull())' in handler
    assert '!group->IsLeader(leaderGuid)' in handler
    queue=load(core/'src/game/LFG/LFGQueue.cpp')
    assert 'playerInfo.pendingTransfer ||' in queue and 'player->GetTeam() != leader->GetTeam()' in queue
    code+=r'''
namespace BotWindow { int LfgJoined=0;void Add(int& n){++n;} }
int urand(int,int){return 0;}
struct Probe {
    struct {bool queued=false;} m_lfgInfo;
    Probe* GetSession(){return this;}
    Probe* bot=this;
    int stateId=0,listingState=-1,probes=0;
    bool submitted=false,awaitingQueue=false,eligible=false,allowIdleListing=false;
    time_t nowValue=1,planUntil=0,retryAfter=0;
    time_t time(void*){return nowValue;}
    int GetRetryState(){return stateId;}
    bool JoinLFG(bool probe){assert(probe);++probes;return eligible;}
    bool useful(){
''' + preflight + r'''
        return true;
    }
};
void Extra(){
    Probe p;
    assert(!p.useful()&&!p.useful()&&p.probes==1);
    p.eligible=true; ++p.stateId;
    assert(p.useful()&&p.useful()&&p.probes==2);
    p.planUntil=0;p.submitted=p.awaitingQueue=true;p.retryAfter=16;
    assert(!p.useful()&&BotWindow::LfgJoined==0);
    p.m_lfgInfo.queued=true;p.nowValue=25;
    assert(!p.useful()&&!p.useful()&&BotWindow::LfgJoined==1);
    ++p.stateId;assert(p.useful());
    Probe q;q.eligible=true;assert(q.useful());q.planUntil=0;q.retryAfter=16;
    assert(!q.useful());q.nowValue=16;assert(q.useful());
}
'''
else:
    code+='void Extra(){}'
if era!='ZERO':
    mount=load(bots/'playerbot/strategy/actions/CheckMountStateAction.cpp')
    body=part(mount,'bool CheckMountStateAction::Mount(', 'bool CheckMountStateAction::UnMount()')
    assert body.index('mount.IsValidLocation') < body.index('ai->RemoveShapeshift()') < body.index('ai->StopMoving()')
    assert body.index('bot->GetItemByEntry') < body.index('ai->StopMoving()')
    assert 'queue do check mount state' not in body
with tempfile.TemporaryDirectory() as tmp:
    (Path(tmp)/'checks.cpp').write_text(code+'\nint main(){Common();Extra();}\n')
    subprocess.run(['cl','/nologo','/EHsc','/std:c++20','/O2','/Fe:checks.exe','checks.cpp'],cwd=tmp,check=True)
    subprocess.run([str(Path(tmp)/'checks.exe')],cwd=tmp,timeout=30,check=True)
print(era,'runtime checks passed')
