"""Check production path work, login recovery, client output and NPC guard code."""
from pathlib import Path
import subprocess,sys,tempfile
core,bot=map(Path,sys.argv[1:3])
era=sys.argv[3]
p=bot/'playerbot'
g=core/'src/game'
def src(f):return f.read_text('utf-8-sig')
def section(s,key,end):
    i=s.index(key)
    return s[i:s.index(end,i+len(key))]
script=src(g/'DBScripts/ScriptMgr.cpp')
view=src(g/'Entities/Player.cpp')
obj=src(g/'Entities/Object.cpp')
sender=src(g/'Entities/UpdateData.cpp')
invite=src(p/'strategy/actions/InviteToGroupAction.cpp')
world=src(g/'World/World.cpp')
assert 'work.completed(sample.total);' in src(g/'Entities/CharacterHandler.cpp')
assert 'if (!NeedsClientBlocks(client))' in obj
assert 'if (wire)\n                object->BuildCreateUpdateBlockForPlayer' in view
assert 'TakeControlAtCreation(static_cast<Unit*>(object), data);' in view
assert 'player->GetMap() != bot->GetMap()' in invite and 'if (!player->InSamePhase(bot->GetPhaseMask()))' in invite
assert 'bot->HasItemCount(5976, 1)' in src(p/'strategy/actions/GuildCreateActions.cpp')
assert 'BotTravelWork::Frontier<TravelNodeStub>' in src(p/'TravelNode.cpp')
if era=='TWO':
    assert world.index('botReads = std::make_unique')<world.index('sPlayerbotAIConfig.Initialize()')<world.index('botReads.reset()')
    assert 'm_script->id == 2131401' in script
guard=section(script,'if (buddy && ((Creature*)buddy)->IsAlive()', '\n            }\n            else')
optional='' if era=='ZERO' else section(script,'static constexpr bool OptionalSceneStep','\n}\n')+'\n}\n'
delivery=section(sender,'    if (!HasData()', '    size_t firstBlock = 0;')
code=r'''
#include <cassert>
#include <random>
#include <utility>
#include "BotTravelWork.h"
#include "BotLoginWork.h"
#include "BotClientView.h"
using uint32=uint32_t;
struct Session {bool socket;bool HasClientSocket() const{return socket;}};
struct Client {Session* s;bool bot;Session* GetSession(){return s;}bool GetPlayerbotAI(){return bot;}};
struct Data {
    bool data;std::vector<int> m_afterCreatePacket;
    bool HasData() const{return data;}
    void send(Session& session,bool& sent) {
'''+delivery+r'''
        sent=true;
    }
};
struct Node {float m_f, m_g;bool open;};
enum {SCRIPT_COMMAND_TERMINATE_SCRIPT=31,SCRIPT_TYPE_RELAY=9,SCRIPT_TYPE_CREATURE_MOVEMENT=8,SCRIPT_COMMAND_TALK=0,SCRIPT_COMMAND_SET_FACING=36,SCRIPT_COMMAND_SEND_AI_EVENT=35};
struct Creature{bool alive;bool IsAlive(){return alive;}int GetEntry(){return 16867;}};
struct Script{int command=31,id=1686711,searchRadiusOrGuid=161593;bool dead=false;bool IsDeadOrDespawnedBuddy(){return dead;}};
struct Log{int errors=0;void outError(const char*,...){++errors;}}sLog;
std::pair<bool,bool> probe(Creature* buddy,Script* m_script){
    const char* m_table="";
'''+guard+r'''
    return {true,buddy!=nullptr};
}
'''+optional+r'''
int main(){
    using Pass=BotTravelWork::TilePass<64>;
    { Pass tiles(0,0);
      assert(!Pass::needsProbe(0,0,-1,0)&&!Pass::needsProbe(0,0,0,64));
      assert(Pass::needsProbe(0,0,63,63)&&!Pass::needsProbe(0,0,63,63));
      assert(Pass::needsProbe(1,0,63,63)&&Pass::needsProbe(0,1,63,63));
      { Pass nested(0,0);assert(Pass::needsProbe(0,0,63,63)); }
      assert(!Pass::needsProbe(0,0,63,63));
    }
    assert(Pass::needsProbe(0,0,63,63));
    std::mt19937 rng(724);std::vector<Node> nodes(256);
    BotTravelWork::Frontier<Node> q;
    for(int n=0;n<30000;++n){
        auto& v=nodes[rng()%nodes.size()];
        v.m_g=v.open?v.m_g-1:10000;v.m_f=v.m_g+rng()%100;
        q.push(&v);
        if(n%2==0){
            auto next=q.take();assert(next&&!next->open);
            for(auto& test:nodes) assert(!test.open||test.m_f>=next->m_f);
        }
    }
    while(q.take()){} for(auto& v:nodes)assert(!v.open);
    BotLoginWork::Work w;w.population(100,4000);w.completed(100000);
    for(int i=0;i<4;++i){assert(!w.eligible(10,0,false));w.completed(5000);}
    assert(w.eligible(10,0,false)&&!w.eligible(10,1,false));
    w.completed(50000);w.completed(51000);w.completed(999);assert(!w.eligible(10,0,false));
    w.completed(1000);assert(w.eligible(10,0,false));w.population(4000,4000);assert(!w.eligible(10,0,false));
    Session human{true},fake{false};
    Client connected{&human,true},ordinary{&human,false},bot{&fake,true},lost{nullptr,true};
    assert(NeedsClientBlocks(&connected)&&NeedsClientBlocks(&ordinary)&&NeedsClientBlocks(&lost));
    assert(!NeedsClientBlocks(&bot));
    bool sent=false;Data d{false,{}};d.send(fake,sent);assert(!sent);
    d.m_afterCreatePacket.push_back(1);d.send(human,sent);assert(!sent);d.send(fake,sent);assert(sent);
    Creature c{false};Script s;
    assert(!probe(&c,&s).second&&!probe(nullptr,&s).second);
    c.alive=true;assert(probe(&c,&s).second);s.dead=true;assert(!probe(&c,&s).second);
    c.alive=false;assert(probe(&c,&s).second);s.command=37;s.dead=false;assert(!probe(&c,&s).first&&sLog.errors==1);
'''
if optional:
    code+=r'''
    for(auto delay:{4000,301000}) assert(OptionalSceneStep(9,10140,delay,0,22243,78252,19));
    assert(!OptionalSceneStep(9,10140,301000,15,22243,78252,19));
    assert(!OptionalSceneStep(9,10140,4000,0,22243,78253,19));
    assert(OptionalSceneStep(8,1686711,18000,36,16867,161593,19));
    assert(OptionalSceneStep(8,1686711,18000,35,16867,161593,23));
    assert(!OptionalSceneStep(8,1686711,0,37,16867,161593,17));
'''
code+='}\n'
with tempfile.TemporaryDirectory() as folder:
    f=Path(folder)
    (f/'sustained.cpp').write_text(code,'utf8')
    subprocess.run(['cl','/nologo','/EHsc','/DENABLE_PLAYERBOTS','/std:c++20','/I'+str(p),'/I'+str(g/'Entities'),'sustained.cpp'],cwd=f,check=True)
    subprocess.run([str(f/'sustained.exe')],cwd=f,check=True,timeout=30)
