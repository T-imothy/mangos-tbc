"""Exercise background movement and scheduling with the production headers."""
from pathlib import Path
import subprocess,sys,tempfile
core,bot=map(Path,sys.argv[1:3])
p=bot/'playerbot'
read=lambda f:f.read_text('utf-8-sig')
ai=read(p/'PlayerbotAI.cpp')
guard=ai[ai.index('bool PlayerbotAI::IsQuietWorldBot()'):ai.index('bool PlayerbotAI::HoldDueMinimalTurn(')]
for key in ('!bot->GetGroup()', 'HasPlayerNearby', 'HasRealPlayerMaster', 'IsBeingTeleported',
            'InBattleGroundQueue', 'HasUrgentCommand', 'IsNonMeleeSpellCasted', 'IsForced()', 'IsTaxiFlying', 'IsInVehicle'):
    assert key in guard,key
assert 'TeleportSafe' not in guard and 'InterruptSpell' not in guard
assert 'sRandomPlayerbotMgr.GetPlayers().empty()' in read(p/'strategy/actions/ReviveFromCorpseAction.cpp')
assert 'planned.cleanTempNodes();' in read(p/'TravelNode.cpp')
assert 'BotBackground::Trip trip(quiet ?' in read(p/'strategy/actions/MoveToTravelTargetAction.cpp')
native=read(core/'src/game/Loot/LootMgr.cpp').split('void Loot::SendGold(Player* player)',1)[1]
assert native.index('m_playersLooting.find(player->GetObjectGuid())') < native.index('NotifyMoneyRemoved();')
loot=read(core/'src/game/Loot/LootHandler.cpp')
start=loot.index('void WorldSession::HandleLootMoneyOpcode(')
handler=loot[start:loot.index('\n}',start)+2]
assert 'packet << guid;\n            ai->QueuePacket(packet);' in read(p/'strategy/actions/LootAction.cpp')
code=r'''
#include "BotBackground.h"
#include "BotDecisionClock.h"
#include <cassert>
#include <cstdio>
#ifdef WRATH
#include "Spells/LightningShieldPolicy.h"
#include "DBScripts/SharthImage.h"
#endif
#include <string>
#define ENABLE_PLAYERBOTS
#define DEBUG_LOG(...)
using uint64=uint64_t;
struct ObjectGuid {uint64 v=0;bool IsEmpty()const{return !v;}bool operator==(ObjectGuid const&)const=default;};
struct WorldPacket {ObjectGuid guid;size_t size()const{return guid.v?8:0;}void operator>>(ObjectGuid& out){out=guid;}};
struct Player {
    bool bot=true; ObjectGuid current{10};
    bool GetPlayerbotAI(){return bot;} bool isRealPlayer(){return !bot;}
    ObjectGuid GetLootGuid(){return current;} ObjectGuid GetObjectGuid(){return {1};}
    std::string GetGuidStr(){return "model";}
};
struct Loot {
    ObjectGuid id{10};bool opened=true;int calls=0;
    ObjectGuid GetLootGuid(){return id;}
    void SendGold(Player* p){if(opened && p->GetObjectGuid().v==1)++calls;}
};
struct Manager {Loot* loot=nullptr;Loot* GetLoot(Player*,ObjectGuid={}){return loot;}} sLootMgr;
struct Logger {int errors=0;void outError(const char*,const char*){++errors;}} sLog;
struct WorldSession {Player* _player;void HandleLootMoneyOpcode(WorldPacket&);};
__HANDLER__
void money(){
    Loot shared;Player bot;WorldSession s{&bot};WorldPacket delayed{{10}}, direct{};
    s.HandleLootMoneyOpcode(delayed);assert(!sLog.errors);
    sLootMgr.loot=&shared;
    bot.current={20};s.HandleLootMoneyOpcode(delayed);assert(!shared.calls);
    bot.current={};s.HandleLootMoneyOpcode(delayed);assert(!shared.calls);
    bot.current={10};shared.opened=false;s.HandleLootMoneyOpcode(delayed);assert(!shared.calls);
    shared.opened=true;shared.id={11};s.HandleLootMoneyOpcode(delayed);assert(!shared.calls);
    shared.id={10};s.HandleLootMoneyOpcode(delayed);assert(shared.calls==1);
    s.HandleLootMoneyOpcode(direct);assert(shared.calls==2);
    bot.bot=false;s.HandleLootMoneyOpcode(direct);assert(shared.calls==3);
    sLootMgr.loot=nullptr;s.HandleLootMoneyOpcode(direct);assert(sLog.errors==1);
}

int main()
{
    money();
    using namespace BotBackground;
    using S=Progress::Step;
    using H=BotDecisionClock::Hold;
    for (uint32_t offset : {0u,0xffffe000u})
    {
        Progress p;
        auto sample=[&](uint32_t t,float x=1,bool move=true,uint32_t epoch=1,uint32_t map=0)
        {return p.observe(offset+t,epoch,map,x,0,0,move,45000);};
        for(unsigned i=0;i<45000;i+=1000)assert(sample(i)==S::None);
        assert(sample(45000)==S::Repath);
        assert(sample(46000,1,false)==S::None);
        for(unsigned i=47000;i<92000;i+=1000)assert(sample(i)==S::None);
        assert(sample(92000)==S::Reselect);
        for(unsigned i=93000;i<180000;i+=1000)assert(sample(i,i/1000.0f)==S::None);
        for(unsigned i=180000;i<225000;i+=1000)assert(sample(i)==S::None);
        assert(sample(225000,1,true,2)==S::None);
        for(unsigned i=226000;i<269000;i+=1000)assert(sample(i,1,true,2)==S::None);
        assert(sample(270000,1,true,2,1)==S::None);
        assert(sample(350000,1,true,2,1)==S::None);
        for(uint32_t i=1;i<=2048;++i)
        {
            BotDecisionClock c;
            uint32_t d=decisionMs(i);
            assert(d>=36000 && d<=44000 && ghostSeconds(i)>=120 && ghostSeconds(i)<=150);
            c.observe(offset,1,true,true,d);
            c.observe(offset+20000,1,true,true,d);
            assert(c.hold(offset+d-1,1)==H::No);
            assert(c.hold(offset+d,1)==H::Begin);
            assert(c.observe(offset+d+200,1,true,false,d).served);
            c.observe(offset+d+201,1,false,true,d);
            assert(c.hold(offset+d+202,1)==H::No);
        }
    }
    assert(maintenance("buy tabard") && maintenance("arcane intellect on party"));
    assert(!maintenance("heal") && !maintenance("summon") && retryMs(1)<retryMs(3) && retryMs(12)==60000);
    int a,b;
    assert(!Trip::graphFirst(&a,true,500000));
    {
        Trip trip(&a);
        assert(!Trip::graphFirst(&a,true,360000) && !Trip::graphFirst(&a,false,500000));
        assert(!Trip::graphFirst(&b,true,500000));
        { Trip other(nullptr); assert(!Trip::graphFirst(&a,true,500000)); }
        assert(Trip::graphFirst(&a,true,500000));
    }
    assert(!Trip::graphFirst(&a,true,500000));
#ifdef WRATH
    using namespace SharthImage;
    for(auto id : {26364,26365,26366,26367,26369,26370,26363,26371,26372,49278,49279})
        assert(LightningShield::IsDischarge(id));
    for(auto id : {0,324,25472,26368,49280,49281})assert(!LightningShield::IsDischarge(id));
    assert(IsOptionalStep(true,530,10025,0,21504,10,0,true,false));
    assert(IsOptionalStep(true,530,10027,0,21504,30,3,false,true));
    assert(!IsOptionalStep(false,530,10027,0,21504,30,3,false,true));
    assert(!IsOptionalStep(true,530,10025,0,21504,10,0,false,false));
    assert(!IsOptionalStep(true,530,10027,0,21503,30,3,false,true));
    assert(!IsOptionalStep(true,0,10025,0,21504,10,0,true,false));
    struct Obj {int entry; int GetEntry()const{return entry;}} npc{18554}, pet{1};
    assert(Actor(&pet,&npc)==&npc && Actor(&npc,&pet)==&npc && Actor(&pet,&pet)==nullptr);
#endif
    puts("movement, timers, 4096 staggered reservations, retry and route guards passed");
}
'''
code=code.replace('__HANDLER__',handler)
with tempfile.TemporaryDirectory() as folder:
    f=Path(folder)
    (f/'recovery.cpp').write_text(code,encoding='utf-8')
    flags=['/DWRATH'] if sys.argv[3]=='TWO' else []
    subprocess.run(['cl','/nologo','/O2','/EHsc','/std:c++20','/I'+str(p),'/I'+str(core/'src/game'),*flags,'recovery.cpp'],cwd=f,check=True)
    subprocess.run([str(f/'recovery.exe')],cwd=f,check=True,timeout=30)
