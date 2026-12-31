"""Run extracted production routines with deterministic terrain, routes, ship and ghost state."""
import subprocess,sys,tempfile
from pathlib import Path
core,bot=map(Path,sys.argv[1:3])
era=sys.argv[3]
def src(p):return p.read_text('utf-8-sig')
def part(t,a,b):
    i=t.index(a)
    return t[i:t.index(b,i+len(a))]
mgr=src(bot/'playerbot/RandomPlayerbotMgr.cpp')
db=src(core/'src/shared/Database/Database.cpp')
login=src(core/'src/game/Entities/CharacterHandler.cpp')
assert 'owner = 0 AND bot IN (' in mgr and mgr.index('BOT_EVENT_PREFETCH')<mgr.index('Saved random-bot events loaded')
assert 'reader.worker->PendingCount()' in db
shutdown=part(db,'void Database::HaltDelayThread()', '\n}')
assert shutdown.index('reader.worker->Stop')<shutdown.index('reader.thread->wait')<shutdown.index('delete reader.thread')<shutdown.index('delete reader.connection')
assert 'cold && !masterAccount && this == &sRandomPlayerbotMgr' in login
assert login.index('lqh->Resolve') < login.index('lqh->DeferredTransport') < login.index('new WorldSession')
sock=src(core/'src/game/Server/WorldSocket.cpp')
reject=part(sock,'if (size < 4 || size > MAX_CLIENT_PACKET_SIZE','auto const body = co_await')
assert 'WORLD_REJECT' in reject and 'break;' in reject and 'malformed packet' in reject
code=r'''
#include <cassert>
#include <chrono>
#include <iostream>
#include <thread>
#include <set>
#include <map>
#include <memory>
#include <unordered_set>
#include "BotAreaIndex.h"
#include "BotRoutes.h"
using uint32=uint32_t;
using BotStartup::AreaIndex;
void terrain()
{
    using namespace std::filesystem;
    auto read=[](uint32 m,float x,float z,int result)
    {return AreaIndex::lookup(m,x,2,z,[=]{return uint16_t(result);});};
    for(auto name:{"maps","vmaps","dbc"}){
        create_directory(name);
        std::ofstream(path(name)/"terrain")<<"one";
    }
    { AreaIndex a(".",7,true);
      assert(read(0,1,2,15)==15 && read(0,1,2,16)==15);
      assert(read(1,1,2,17)==17 && read(1,1,3,18)==18 && read(0,1.01f,2,55)==55);
      assert(read(3,0,0,0)==0 && read(3,0,0,5)==5);
      assert(a.hits==1 && a.misses==6 && a.save());
      std::thread other([&]{assert(read(0,1,2,104)==104);}); other.join(); }
    assert(read(0,1,2,20)==20);
    { AreaIndex a(".",7,true); assert(read(0,1,2,19)==15 && a.hits==1 && !a.save()); }
    { AreaIndex a(".",3,true); assert(read(0,1,2,20)==20); }
    { AreaIndex a(".",7,false); assert(read(0,1,2,22)==22); }
    std::ofstream("vmaps/terrain",std::ios::app)<<"changed";
    { AreaIndex a(".",7,true); assert(read(0,1,2,21)==21 && a.save()); }
    auto file="playerbot-areas-v1.bin";
    { std::fstream f(file,std::ios::in|std::ios::out|std::ios::binary); f.seekp(-2,std::ios::end); f.put('x'); }
    { AreaIndex a(".",7,true); assert(read(0,1,2,23)==23 && a.save()); }
    resize_file(file,12);
    { AreaIndex a(".",7,true); assert(read(0,1,2,24)==24); }
}
struct TravelNode {
    BotStartup::Routes<TravelNode> reach;
    uint32 id=0;
    std::map<TravelNode*,int> links;
    auto* getLinks(){return &links;}
    bool isImportant(){return (id%2)==0;}
    uint32 getMapId(){return id%3;}
    std::vector<TravelNode*> getNodeMap(bool,std::vector<TravelNode*>,bool);
};
''' + part(src(bot/'playerbot/TravelNode.cpp'),'std::vector<TravelNode*> TravelNode::getNodeMap(', 'bool TravelNode::isUselessLink') + r'''
void routes()
{
    std::vector<TravelNode> v(140);
    for(uint32 i=0;i<v.size();++i){
        v[i].id=i;
        for(auto d:{1,3,6,11})v[i].links[&v[(i+d)%v.size()]]=0;
    }
    std::vector<TravelNode*> vertices;
    for(auto& node:v)vertices.push_back(&node);
    auto get=[](TravelNode* n)->auto& {return n->reach;};
    TravelNode outside;
    v[0].links[&outside]=1;
    assert(!BotStartup::Routes<TravelNode>::build(vertices,get));
    v[0].links.erase(&outside);
    // A one-way edge into the cycle must not create a return path.
    outside.links[&v[0]]=1;
    vertices.push_back(&outside);
    assert(BotStartup::Routes<TravelNode>::build(vertices,get));
    for(auto* node:vertices){
        auto full=node->getNodeMap(false,{},false);
        assert(full.size()==node->reach.size());
        for(auto* dest:full)assert(node->reach.contains(dest));
    }
    assert(!v[0].reach.contains(&outside)&&outside.reach.contains(&v[0]));
    outside.reach.erase(&v[0]);assert(!outside.reach.contains(&v[0])&&v[0].reach.contains(&v[0]));
    outside.reach.clear();assert(outside.reach.empty());
    outside.reach.populate({&outside});assert(outside.reach.size()==1);
    for(auto& origin:v)for(bool same:{false,true})for(bool important:{false,true}){
        std::vector<TravelNode*> original{&origin},result,ignore{&v[3],&v[4],&v[15]};
        for(size_t i=0;i<original.size();++i){
            auto p=original[i];
            if(!important||p->isImportant())result.push_back(p);
            for(auto [q,x]:p->links){
                if(same&&q->getMapId()!=origin.getMapId())continue;
                if(std::find(ignore.begin(),ignore.end(),q)==ignore.end()&&std::find(original.begin(),original.end(),q)==original.end())original.push_back(q);
            }
        }
        assert(origin.getNodeMap(important,ignore,same)==result);
    }
}
constexpr int PLAYER_LOGIN_QUERY_LOADFROM=1,HIGHGUID_MO_TRANSPORT=2;
struct Field{uint32 value=0;uint32 GetUInt32(){return value;}};
struct Row{Field fields[31];uint32 GetFieldCount(){return 31;} Field* Fetch(){return fields;}};
struct ObjectGuid{int kind;uint32 id;};
struct Map{bool ship=false;bool GetTransport(ObjectGuid guid){return ship && guid.id==SHIP;}};
struct Entry{bool instance=false;bool Instanceable()const{return instance;}};
struct Route{bool inInstance=false;std::set<uint32> mapsUsed{0,1};uint32 counter=74;};
struct TransportMgr{Route route; Route* GetTransportTemplate(uint32 id){return id==175080?&route:nullptr;}} sTransportMgr;
struct Store{Entry entry;Entry* LookupEntry(uint32){return &entry;}} sMapStore;
struct Maps{Map maps[2];template<class F>void DoForAllMapsWithMapId(uint32 id,F f){f(&maps[id]);}}sMapMgr;
struct Log{void outPerformance(const char*,...){} }sLog;
struct Holder{
    std::unique_ptr<Row> data=std::make_unique<Row>();
    auto GetResult(int){return std::move(data);}
    void SetResult(int,std::unique_ptr<Row> r){data=std::move(r);}
''' +part(login,'    bool DeferredTransport()', '    PlayerbotHolder* Resolve')+r'''
};
void transports(){
    Holder h;
    assert(!h.DeferredTransport());
    h.data->fields[30].value=175080;
    auto* initial=h.data.get();
    assert(h.DeferredTransport()&&h.data.get()==initial);
    sMapMgr.maps[1].ship=true;
    assert(!h.DeferredTransport()&&h.data.get()==initial);
    sMapMgr.maps[1].ship=false;
    for(int i=0;i<3;++i)assert(h.DeferredTransport());
    assert(!h.DeferredTransport()&&h.data.get()==initial);
    Holder z;z.data->fields[30].value=175080;
    sTransportMgr.route.inInstance=true;assert(!z.DeferredTransport());
    sTransportMgr.route.inInstance=false;sMapStore.entry.instance=true;assert(!z.DeferredTransport());
    sMapStore.entry.instance=false;z.data->fields[30].value=194;assert(!z.DeferredTransport());
}
enum{PLAYER_FLAGS,PLAYER_FLAGS_GHOST};
struct Config{bool GetBoolDefault(const char*,bool b){return b;}}sConfig;
struct PlayerbotAI{bool master=false;bool HasRealPlayerMaster(){return master;}bool HasActivePlayerMaster(){return master;}};
struct WorldPosition{int map=1;bool valid=true;int getMapId()const{return map;}bool isValid()const{return valid;}};
struct Event{bool owner=false;bool getOwner(){return owner;}};
struct Player{
    bool group=false,bg=false,queued=false,alive=false,loading=false,real=false,inWorld=true,dungeon=false,transport=false;
    bool isRealPlayer(){return real;}bool GetGroup(){return group;}bool IsInWorld(){return inWorld;}
    bool IsAlive(){return alive;}bool HasFlag(int,int){return !alive;}
    bool IsBeingTeleported(){return loading;}bool GetTransport(){return transport;}bool InBattleGround(){return bg;}bool InBattleGroundQueue(){return queued;}
    int GetInstanceId(){return 0;}Player* GetMap(){return this;}bool IsDungeon(){return dungeon;}int GetMapId(){return 1;}
};
struct Players{std::vector<int> v;auto& GetPlayers(){return v;}}sRandomPlayerbotMgr;
''' +part(src(bot/'playerbot/strategy/actions/ReviveFromCorpseAction.cpp'),'bool BackgroundGhost(', '\n}')+r'''
}
int main(){
    terrain();routes();transports();
    Player b;PlayerbotAI a;Event e;WorldPosition p;
    auto ok=[&]{return BackgroundGhost(&a,&b,e,p);};
    assert(ok());
    for(auto f:{&b.group,&b.bg,&b.queued,&b.alive,&b.loading,&b.real,&b.dungeon,&b.transport,&a.master,&e.owner}){
        *f=true;assert(!ok());*f=false;
    }
    b.inWorld=false;assert(!ok());b.inWorld=true;p.map=0;assert(!ok());p.map=1;
    p.valid=false;assert(!ok());p.valid=true;sRandomPlayerbotMgr.v.push_back(1);assert(!ok());
}
'''
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp)
    (p/'speed.cpp').write_text(code.replace('==SHIP','=='+('74' if era=='TWO' else '175080')))
    subprocess.run(['cl','/nologo','/EHsc','/std:c++20','/O2','/I'+str((bot/'playerbot').resolve()),'speed.cpp'],cwd=tmp,check=True)
    subprocess.run([str(p/'speed.exe')],cwd=tmp,timeout=30,check=True)
print(era,'cache, graph, login, transport and ghost guards passed')
