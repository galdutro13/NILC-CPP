# Only for the two historical sources exported in BENCHMARK_CORRECOES.md.
# Both predate the explicit include in b4952c0. Apply the same include to
# the same translation unit on both sides, without modifying either tree.
if(PROJECT_NAME STREQUAL "nilc_cpp")
  if(NOT NILC_CUDA)
    message(FATAL_ERROR "Use perf/api.cmake for CPU benchmarks")
  endif()
  file(SHA256 "${CMAKE_CURRENT_SOURCE_DIR}/src/engine.cpp" engine_sha)
  if(NOT engine_sha MATCHES "^(bc31848ad1c9a2d4a005bbfbff3583bc4b53847afe774d6f7b9f9a7402a5340b|84a0424aae832865ef68e228e2d772db6eacd228f0a388a0a4c6b476cbcfbae4)$")
    message(FATAL_ERROR "Expected the frozen engine.cpp of 9982d77 or 22a1704")
  endif()
  set_property(SOURCE src/engine.cpp APPEND PROPERTY COMPILE_OPTIONS -include future)
  include("${CMAKE_CURRENT_LIST_DIR}/perf/api.cmake")
endif()
