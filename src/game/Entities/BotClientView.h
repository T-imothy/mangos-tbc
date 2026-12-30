#pragma once

// Only elide wire blocks that SendData discards. A player running AI
// through a real connection still needs every object update.
template<class Client>
inline bool NeedsClientBlocks(Client* viewer)
{
#ifdef ENABLE_PLAYERBOTS
    if (viewer && viewer->GetPlayerbotAI())
        if (auto* session = viewer->GetSession())
            return session->HasClientSocket();
#endif
    return true;
}
