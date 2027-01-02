"""Exercise terrain worker cancellation, expiration boundaries and Classic year changes."""
import sys, subprocess, tempfile
from pathlib import Path
game = Path(sys.argv[1]) / 'src/game'
source = (game/'AuctionHouse/AuctionHouseMgr.cpp').read_text(encoding='utf-8-sig')
start = source.index('void AuctionHouseObject::Update()')
update = source[start:source.index('\n}',start)+2]
classic = (game/'World/HonorDate.h').exists()
code = r'''
#include "World/StartupTerrain.h"
#include <cassert>
#include <fstream>
#include <map>
#include <set>
#include <chrono>

struct AuctionEntry {
    unsigned Id, itemGuidLow, owner=0, bid=0, bidder=0;
    time_t expireTime=1, moneyDeliveryTime=0;
    void AuctionBidWinning() { ++wins; }
    void DeleteFromDB() { ++deleted; }
    static inline int wins=0, deleted=0;
};
struct Item {};
struct {
    std::map<unsigned, Item*> items;
    Item* GetAItem(unsigned i) {return items.at(i);}
    void RemoveAItem(unsigned i){items.erase(i);}
    void SendAuctionExpiredMail(AuctionEntry*) { ++mail; }
    void SendAuctionSuccessfulMail(AuctionEntry*) {assert(false);}
    int mail=0;
} sAuctionMgr;
struct { time_t GetGameTime() {return 100;} } sWorld;
struct {
    unsigned batches=0, calls=0;
    bool active=false;
    std::set<int> auctions, items;
    void BeginTransaction() {assert(!active); active=true;}
    void Execute(const char* sql) {
        assert(active);
        std::string s(sql);
        auto& dest = s.find("DELETE FROM auction WHERE id IN (")==0 ? auctions : items;
        if (&dest==&items) assert(s.find("DELETE FROM item_instance WHERE guid IN (")==0);
        auto i=s.find('(')+1;
        unsigned count=0;
        while(i<s.size()) {
            auto j=s.find_first_of(",)",i);
            assert(j!=std::string::npos && ++count<=128);
            assert(dest.insert(std::stoi(s.substr(i,j-i))).second);
            i=j+1;
        }
        ++calls;
    }
    void CommitTransaction(){assert(active);active=false;++batches;}
} CharacterDatabase;
using AuctionEntryMap=std::map<unsigned,AuctionEntry*>;
struct AuctionHouseObject {AuctionEntryMap AuctionsMap; void Update();};
#define MANGOS_ASSERT assert
__AUCTION__
#ifdef CLASSIC
#include "World/HonorDate.h"
void calendar() {
    using namespace HonorDate;
    using namespace std::chrono;
    auto packed=[](sys_days d) {
        auto y=year_month_day{d}.year();
        return (unsigned(int(y)-1900)<<16) | unsigned((d-sys_days(y/January/1)).count());
    };
    for (sys_days d=1999y/January/1;d<2102y/January/1;d+=std::chrono::days(1)) {
        for(int delta:{-7,-1,0,1,7})
            assert(shift(packed(d),delta)==packed(d+std::chrono::days(delta)));
        for(unsigned reset=0;reset<7;++reset){
            unsigned dow=weekday(d).c_encoding();
            auto v=lastReset(packed(d),dow,reset);
            assert(v==packed(d-std::chrono::days((dow+7-reset)%7)));
        }
    }
    assert(normalizeSchedule(8257906u)==8323077u);
    assert(!valid(0) && !valid(8257906u));
    unsigned week=shift(lastReset(8323072u,5,3),-7);
    int previous=0;
    while (8257893u < week) {week=shift(week,-7);++previous;}
    assert(previous <= 2);
}
#endif
int main(){
#ifdef CLASSIC
    calendar();
#endif
    for (unsigned n:{0,1,127,128,129,257,16860}){
        CharacterDatabase={};
        AuctionHouseObject h;
        for(unsigned id=1;id<=n;++id){
            h.AuctionsMap[id]=new AuctionEntry{id,id+20000};
            sAuctionMgr.items[id+20000]=new Item;
        }
        h.AuctionsMap[n+1]=new AuctionEntry{n+1,0,9};
        h.AuctionsMap[n+2]=new AuctionEntry{n+2,0,0,99};
        h.AuctionsMap[n+3]=new AuctionEntry{n+3,0,0,0,0,101};
        h.Update();
        assert(h.AuctionsMap.size()==2 && sAuctionMgr.items.empty());
        assert(AuctionEntry::wins==1 && sAuctionMgr.mail==1);
        AuctionEntry::wins=sAuctionMgr.mail=0;
        for(auto& [i,x]:h.AuctionsMap) delete x;
        assert(CharacterDatabase.batches==(n+127)/128);
        assert(CharacterDatabase.calls==CharacterDatabase.batches*2);
        assert(CharacterDatabase.auctions.size()==n && CharacterDatabase.items.size()==n);
        for(unsigned i=1;i<=n;++i) assert(CharacterDatabase.auctions.count(i)&&CharacterDatabase.items.count(i+20000));
    }
    namespace fs=std::filesystem;
    fs::create_directory("maps");
    for(int i=0;i<512;i++) std::ofstream("maps/000"+std::to_string(i)+".map")<<"x";
    std::ofstream("maps/2001234.map")<<"ignore";
    std::ofstream("maps/0009999.exe")<<"ignore";
    ManTech::StartupTerrain disabled(".",0,1);
    assert(disabled.files()==0);
    ManTech::StartupTerrain t(".",4,1);
    for(int i=0;i<1000 && t.files()<512;i++) std::this_thread::sleep_for(std::chrono::milliseconds(5));
    t.stop();
    assert(t.files()==512 && !t.failures());
    for(int i=0;i<30;i++) {
        ManTech::StartupTerrain early(".",16,1);
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
        early.stop();
    }
}
'''.replace('__AUCTION__',update)
with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp)
    (folder/'boot.cpp').write_text(code,encoding='utf-8')
    flags=['/DCLASSIC'] if classic else []
    subprocess.run(['cl','/nologo','/EHsc','/std:c++20','/I'+str(game),*flags,'boot.cpp'],cwd=tmp,check=True)
    subprocess.run([str(folder/'boot.exe')],cwd=tmp,check=True,timeout=35)
