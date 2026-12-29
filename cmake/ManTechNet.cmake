# Keep the fetched cm_base tree pristine. Build a local variant of the four
# files that own socket buffers / accept queues. Refuse drift at upgrade time.
get_target_property(_netroot cm_net SOURCE_DIR)
set(_netout "${CMAKE_CURRENT_BINARY_DIR}/mantech-net")
function(net_replace before after)
  string(FIND "${body}" "${before}" found)
  if(found EQUAL -1)
    message(FATAL_ERROR "Review cm_base queue accounting for ${file}")
  endif()
  string(REPLACE "${before}" "${after}" body "${body}")
  set(body "${body}" PARENT_SCOPE)
endfunction()
foreach(file IN ITEMS include/cm/net/Connection.h include/cm/net/Server.h src/Connection.cpp src/Server.cpp)
  set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${_netroot}/${file}")
  file(READ "${_netroot}/${file}" body)
  if(file STREQUAL "include/cm/net/Connection.h")
    net_replace("#include <cm/bytes/Expected.h>" "#include <cm/bytes/Expected.h>\n#include <Memory/NetworkReservation.h>")
    net_replace("    std::size_t max_waiting =" "    std::size_t global_waiting = std::size_t{256} << 20U;\n    std::size_t max_waiting =")
    net_replace("    std::size_t m_flying =" "    ManTech::NetworkReservation m_queuedBudget, m_writingBudget;\n    std::size_t m_flying =")
    net_replace([=[            m_waiting.resize(at + size);
            try
            {]=] [=[            try
            {
                m_waiting.resize(at + size);]=])
    net_replace("                m_waiting.resize(at);" "                m_queuedBudget.release_one(size);\n                m_waiting.resize(at);")
  elseif(file STREQUAL "src/Connection.cpp")
    net_replace([=[    // One message is always taken, however long.
    auto const waiting = m_waiting.size() + m_flying;
    if (waiting == 0 || waiting + size <= m_options.max_waiting)]=] [=[    // Reserve before copying, including the first message. Both batches
    // are protected by the connection mutex.
    if (m_queuedBudget.reserve(size, m_writingBudget, m_options.max_waiting, m_options.global_waiting))]=])
    net_replace("        m_writing.swap(m_waiting);" "        m_writingBudget.take(m_queuedBudget);\n        m_writing.swap(m_waiting);")
    net_replace("    m_waiting = {};" "    m_queuedBudget.clear();\n    m_waiting = {};")
  elseif(file STREQUAL "include/cm/net/Server.h")
    net_replace("    Options connection = {};" "    Options connection = {};\n    int listen_backlog = 0;")
  else()
    net_replace("acceptor.listen(asio::socket_base::max_listen_connections, error);" "acceptor.listen(options.listen_backlog > 0 ? options.listen_backlog : asio::socket_base::max_listen_connections, error);")
  endif()
  file(GENERATE OUTPUT "${_netout}/${file}" CONTENT "${body}")
endforeach()
set_property(TARGET cm_net PROPERTY SOURCES "${_netout}/src/Connection.cpp" "${_netout}/src/Server.cpp" "${_netroot}/src/LocalUser.cpp")
target_include_directories(cm_net BEFORE PUBLIC "${_netout}/include" "${CMAKE_SOURCE_DIR}/src/shared")
