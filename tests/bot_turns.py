"""Exercise the live AI methods, time rollover, transfers and grid parity."""
from pathlib import Path
import subprocess,sys,tempfile,re
core,bot=map(Path,sys.argv[1:3])
p=bot/'playerbot'
read=lambda f:f.read_text('utf-8-sig')
m=read(core/'src/game/Maps/Map.cpp')
ai=read(p/'PlayerbotAI.cpp')
base=read(p/'PlayerbotAIBase.cpp')
h=read(p/'PlayerbotAIBase.h')
slot=m.index('if (queueMinimal)')
assert m.index('if (plr->GetPlayerbotAI()->AdvanceMinimalUpdateDelay')<m.index('HoldDueMinimalTurn(batchStamp)',slot)<m.index('m_idleBotDueUpdates.push_back',slot)
assert 'decisionClock.observe' in ai and 'decisionClock.hold' in ai
assert 'if (fairTurns && stagger && IsContinent()' in m
assert 'plr->InBattleGroundQueue() || plr->InBattleGround()' in m and 'plr->GetPlayerbotAI()->HasUrgentCommand()' in m
assert 'ScheduleNextMinimalUpdate' in read(core/'src/game/Maps/MapWorkers.h')
travel=read(p/'TravelMgr.cpp')
assert 'IndexPopulatedGrids(populatedGrids, guidpMap);' in travel
assert 'BotStartup::StaticArea(point)' in travel and 'BotStartup::StaticPoint taxiPosition' in read(p/'PlayerbotFactory.cpp')
def method(name):
    i=base.index(name)
    return base[i:base.index('\n}',i)+2]+'\n'
code=r'''
#include "BotDecisionClock.h"
#include "BotLoginWork.h"
#include <cassert>
#include <algorithm>
#include <cstdint>
#include <iterator>
#include <vector>
#include <unordered_map>
#include <iostream>
using uint32=uint32_t;using int32=int32_t;
struct Config {uint32 passiveDelay=10000,reactDelay=100;} sPlayerbotAIConfig;
struct PlayerbotAIBase{
    uint32 aiInternalUpdateDelay=0;
    bool HasUrgentCommand()const{return false;}
    bool AdvanceMinimalUpdateDelay(uint32);
    void ScheduleNextMinimalUpdate(uint32,uint32);
    void YieldAIInternalThread(bool);
    CHECK_DELAY
};
'''.replace('CHECK_DELAY',next(x for x in h.splitlines() if 'bool CanUpdateAIInternal()' in x))
code+=method('bool PlayerbotAIBase::AdvanceMinimalUpdateDelay')+method('void PlayerbotAIBase::ScheduleNextMinimalUpdate')+method('void PlayerbotAIBase::YieldAIInternalThread')
code+=r'''
struct Grid {uint32 x_coord,y_coord;};
struct Point {uint32 map; Grid coords;uint32 getMapId() const{return map;}Grid getGridPair() const{return coords;}};
struct Logger {void outString(const char*)const{}} sLog;
struct Maps {bool LookupEntry(uint32 m)const{return m!=2;}}sMapStore;
using EntryGuidps=std::unordered_map<int32,std::vector<Point>>;
'''+travel[travel.index('    template<class Grids>'):travel.index('\n}',travel.index('    template<class Grids>'))]+r'''
using Hold=BotDecisionClock::Hold;
int main(){
    bool grids[5][3][3]{};
    EntryGuidps entries{{1,{{1,{0,0}},{1,{0,0}},{2,{1,1}},{0,{1,5}}}},{-12,{{0,{2,1}},{4,{2,2}},{6,{1,1}}}}};
    IndexPopulatedGrids(grids,entries,1);
    assert(grids[1][0][0]&&!grids[0][2][1]);
    IndexPopulatedGrids(grids,entries);
    int sum=0;for(auto& g:grids)for(auto& row:g)for(bool v:row)sum+=v;
    assert(sum==3&&grids[0][2][1]&&grids[4][2][2]);
    BotLoginWork::Work w;w.population(50,100);
    w.completed(128000);assert(!w.eligible(12,0,false));
    w.completed(56000);assert(!w.eligible(12,0,false));
    w.completed(13000);assert(w.eligible(12,0,false)&&!w.eligible(12,1,false)&&!w.eligible(12,0,true));
    using Clock=BotDecisionClock;
    for(uint32 start:{0u,0xffff8000u}){
        Clock c;
        for(uint32 i=0;i<6;i++)c.observe(start+i*10000,7,true,true);
        assert(c.hold(start+59999,7)==Hold::No);
        assert(c.hold(start+60000,7)==Hold::Begin);
        assert(c.hold(start+60001,7)==Hold::Keep);
        auto r=c.observe(start+61000,7,true,false);assert(r.served&&r.gap==61000);
        assert(c.hold(start+62000,7)==Hold::No);
        for(unsigned k=0;k<4;k++){
            Clock transfer;
            for(uint32 i=0;i<6;i++)transfer.observe(start+i*10000,9,true,true);
            assert(transfer.hold(start+60000,9)==Hold::Begin);
            if(k==0)assert(transfer.hold(start+60020,10)==Hold::Expired);
            if(k==1)assert(transfer.hold(start+62500,9)==Hold::Expired);
            if(k==2)assert(!transfer.observe(start+60020,9,false,false).served);
            if(k==3)assert(!transfer.observe(start+95000,9,true,false).served);
            assert(transfer.hold(start+95001,9)==Hold::No);
        }
    }
    // Replay unattended, eligible AI with no combat, action delays or worker backlog.
    for(unsigned cadence:{15u,18u})for(int varied:{0,1}){
        int missed[2]={}; uint32 worst=0;
        const unsigned dt=cadence==15?50:60;
        for(int enabled:{0,1}) for(unsigned guid=1;guid<=2048;guid++){
            Clock c; PlayerbotAIBase timer;
            uint32 last=0,secs=0,random=8192,count=0;
            for(uint32 tick=1;secs<600000;tick++){
                random=random*1664525+1013904223;
                uint32 elapsed=varied?dt-2+(random>>16)%5:dt;
                secs+=elapsed;
                if((tick+guid)%cadence==0){
                    timer.aiInternalUpdateDelay=timer.aiInternalUpdateDelay>elapsed?timer.aiInternalUpdateDelay-elapsed:0;
                    if(timer.CanUpdateAIInternal()){
                        if(enabled)worst=std::max(worst,secs-last);
                        c.observe(secs,1,true,false);last=secs;count++;
                        timer.YieldAIInternalThread(true);
                    }
                }else if(timer.AdvanceMinimalUpdateDelay(elapsed)){
                    auto hold=enabled?c.hold(secs,1):Hold::No;
                    if(hold==Hold::Begin||hold==Hold::Keep)continue;
                    c.observe(secs,1,true,true);
                    timer.YieldAIInternalThread(true);
                    timer.ScheduleNextMinimalUpdate(guid,4000);
                }
            }
            if(!count)++missed[enabled];
            if(enabled)worst=std::max(worst,secs-last);
        }
        std::cout<<"cadence "<<cadence<<" variable "<<varied<<" missed before "<<missed[0]<<" after "<<missed[1]<<" max gap ms "<<worst<<"\n";
        assert(missed[0]>0&&!missed[1]&&worst<=76000);
    }
}
'''
code=code.replace('reactDelay=100;', 'reactDelay='+('100' if sys.argv[3]=='ZERO' else '500')+';')
with tempfile.TemporaryDirectory() as folder:
    f=Path(folder)
    (f/'turns.cpp').write_text(code,encoding='utf-8')
    subprocess.run(['cl','/nologo','/O2','/EHsc','/std:c++20','/I'+str(p),'turns.cpp'],cwd=f,check=True)
    subprocess.run([str(f/'turns.exe')],cwd=f,check=True,timeout=40)
