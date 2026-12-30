"""Exercise production scheduling, SQL queue ordering and delayed chat without a realm."""
import subprocess,sys,tempfile
from pathlib import Path
core,bots=map(lambda f: Path(f).resolve(),sys.argv[1:3])
bots=bots/'playerbot'
def read(p):return p.read_text('utf-8-sig')
def body(t,start,end):
    i=t.index(start)
    return t[i:t.index(end,i+len(start))]
db=core/'src/shared/Database'
header=read(db/'SqlOperations.h')
ops=read(db/'SqlOperations.cpp')
mgr=read(bots/'PlayerbotMgr.cpp')
random=read(bots/'RandomPlayerbotMgr.cpp')
handler=read(core/'src/game/Entities/CharacterHandler.cpp')
world=read(core/'src/game/World/World.cpp')
assert 'if (!firstBot || player->GetGroup() || player->GetOriginalGroup())' in random
assert 'initialLoad.paused = memoryAdmissionPaused || averageWorldDiff > recoverWorldDiff' in random
assert 'm_holder->startupBot' in ops and 'm_queue->Add(m_callback, m_highPriority);' in ops
assert handler.index('holder->SetSize(MAX_PLAYER_LOGIN_QUERY + 1)') < handler.index('CharacterDatabase.DelayBotStartupHolder')
assert 'SELECT EXISTS(SELECT 1 FROM character_social' in handler
assert 'sRandomPlayerbotMgr.OnPlayerLogin(bot, initial);' in handler
assert 'sample && sample->friendState >= 0 && !sWorld.GetActiveAndQueuedSessionCount()' in mgr
assert 'CharacterDatabase.PQuery("SELECT 1 FROM character_social' in mgr
assert 'sample->defer && this == &sRandomPlayerbotMgr && !master && !group' in mgr
assert 'ai->SetStartupChatPending(false)' in mgr.split('void PlayerbotHolder::OnBotLogin(',1)[1]
assert world.index('DrainStartupChannels();') < world.index('UpdateResultQueue();') < world.index('BotLoginWork::spare(') < world.index('const uint32 performanceTotalElapsed =')
assert 'startup.eligible(GetUptime(), GetActiveAndQueuedSessionCount(), IsStopped() || IsShutdowning())' in world
assert 'BOT_LOGIN_COST' in world and 'BOT_LOGIN_SLOW' in handler
for name in ['load','beforeMap','map','afterMap','roster','ai','strategies','finish']:
    assert '->'+name+');' in handler+mgr or 'sample.'+name+');' in handler
code=r'''
#include <cassert>
#include <queue>
#include <functional>
#include <mutex>
#include <memory>
#include <iostream>
#include "BotLoginWork.h"
using uint32=uint32_t;
static uint32 ms=0;
struct WorldTimer{static uint32 getMSTime(){return ms;}static uint32 getMSTimeDiff(uint32 x,uint32 y){return y-x;}};
struct{bool GetBoolDefault(const char*,bool b){return b;}int GetIntDefault(const char*,int n){return n;}}sConfig;
struct{int count=0;template<class...T>void outPerformance(T...){++count;}}sLog;
namespace MaNGOS{struct IQueryCallback{std::function<void()> call;void Execute(){call();}};}
'''+body(header,'class SqlResultQueue\n{','class SqlQuery :')+body(ops,'void SqlResultQueue::Update','bool SqlQueryHolder::Execute')+r'''
struct PlayerbotAI {
    bool pending=true;
    bool StartupChatPending(){return pending;}
    void SetStartupChatPending(bool b){pending=b;}
};
struct Player{
    PlayerbotAI ai;
    bool busy=false,world=true,session=true;
    PlayerbotAI* GetPlayerbotAI(){return &ai;}
    bool IsBeingTeleported(){return busy;}
    bool IsInWorld(){return world;}
    bool GetSession(){return session;}
};
struct{bool stop=false;bool IsStopped(){return stop;}} sWorld;
struct PlayerbotHolder{
    Player player;
    int joined=0;
    Player* GetPlayerBot(uint32 g){return g==1?&player:nullptr;}
    void JoinChatChannels(Player*){++joined;}
    void DrainStartupChannels();
};
'''+body(mgr,'void PlayerbotHolder::DrainStartupChannels()','void PlayerbotHolder::OnBotLogin(')+r'''
int main(){
    using namespace BotLoginWork;
    auto& work=state();
    assert(!work.eligible(1,0,false));
    work.population(0,6000);
    assert(work.eligible(599,0,false));
    assert(!work.eligible(600,0,false)&&!work.eligible(1,1,false)&&!work.eligible(1,0,true));
    work.paused=true;assert(!work.eligible(1,0,false));work.paused=false;
    work.population(6000,6000);work.population(3000,6000);assert(!work.eligible(2,0,false));
    auto el=[](){return ms;};auto ok=[](){return true;};auto run=[](){ms+=6;return true;};
    assert(spare(0,el,ok,run)==0&&ms==0);
    ms=40;assert(spare(24,el,ok,run)==0);
    ms=36;assert(spare(24,el,ok,run)==1&&ms==42);
    ms=5;assert(spare(24,el,ok,run)==3&&ms==23);
    ms=3;assert(spare(24,el,ok,[](){ms+=300;return true;})==1);
    ms=5;assert(spare(24,el,[](){return ms<10;},run)==1);
    SqlResultQueue q;
    std::vector<int> order;
    auto add=[&](int id,bool high,bool cold){
        q.Add(new MaNGOS::IQueryCallback{[&,id](){order.push_back(id);ms+=6;}},high,cold);
    };
    add(1,false,true);add(2,true,false);add(3,false,false);add(4,false,true);
    assert(!q.TryStartupCallback()&&q.PendingCount()==4);
    q.Update(5);assert(order.back()==2);
    assert(q.TryStartupCallback()&&order.back()==1);
    assert(!q.TryStartupCallback()&&q.PendingCount()==2);
    q.Update(5);assert(order.back()==3);assert(q.TryStartupCallback()&&order.back()==4);
    assert(!q.TryStartupCallback());
    q.Add(new MaNGOS::IQueryCallback{[&](){ms+=60;add(6,true,false);}},false,true);
    add(7,false,true);ms=0;
    assert(q.TryStartupCallback()&&sLog.count==1);
    assert(!q.TryStartupCallback());q.Update(5);assert(order.back()==6);
    assert(q.TryStartupCallback()&&order.back()==7);
    PlayerbotHolder holder;
    work.channels={1,2};holder.player.busy=true;holder.DrainStartupChannels();
    assert(work.channels.size()==1&&holder.joined==0);
    holder.player.busy=false;holder.DrainStartupChannels();assert(holder.joined==1);
    work.channels={1,1,2,1,2,1,1,2};holder.DrainStartupChannels();
    assert(work.channels.size()==2&&holder.joined==1);
    holder.player.session=false;holder.DrainStartupChannels();assert(work.channels.empty()&&holder.joined==1);
    Sample s;s.total=53000;s.load=24000;s.friendState=0;work.metrics.add(s);
    assert(work.metrics.count==1&&work.metrics.slow==1&&work.metrics.peak==53000&&work.metrics.load==24000&&!work.metrics.fallback);
    // Replay 6 ms callbacks and 10 ms other work at 20 ticks/s. Identical
    // FIFO with the boost enabled must finish sooner without crossing 50 ms.
    for(int enabled:{0,1}){
        for(int i=0;i<6000;++i)add(i,false,true);
        int ticks=0;
        while(q.PendingCount()){
            ms=10;q.Update(5);
            spare(enabled?24:0,el,ok,[&](){return q.TryStartupCallback();});
            assert(ms<=44);++ticks;
        }
        assert(ticks==(enabled?1500:6000));
        for(int i=0;i<6000;++i)assert(order[order.size()-6000+i]==i);
    }
    std::cout<<"admission policy, priority and FIFO, callback limits, telemetry, reconnect and delayed chat passed\n";
}
'''
with tempfile.TemporaryDirectory() as td:
    p=Path(td)
    (p/'test.cpp').write_text(code,'utf8')
    subprocess.run(['cl','/nologo','/EHsc','/std:c++20','/I'+str(bots),'test.cpp'],cwd=p,check=True)
    subprocess.run([str(p/'test.exe')],cwd=p,check=True,timeout=15)
