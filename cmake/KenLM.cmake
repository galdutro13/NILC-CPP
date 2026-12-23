# Build the pinned KenLM 0.3.0 in a private directory. Work on copies so
# that all translation units see the same layout, including the public
# headers, and so the baseline and the installed sources remain unchanged.
set(ken_private "${CMAKE_CURRENT_BINARY_DIR}/kenlm-portable")
file(GLOB_RECURSE ken_files RELATIVE "${KENLM}"
    "${KENLM}/lm/*.cc" "${KENLM}/lm/*.hh" "${KENLM}/lm/*.h"
    "${KENLM}/util/*.cc" "${KENLM}/util/*.hh" "${KENLM}/util/*.h"
    "${KENLM}/python/score_sentence.*")
list(REMOVE_ITEM ken_files "util/murmur_hash.cc" "lm/value.hh")
foreach(path IN LISTS ken_files)
  configure_file("${KENLM}/${path}" "${ken_private}/${path}" COPYONLY)
endforeach()
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
    "${KENLM}/util/murmur_hash.cc" "${KENLM}/lm/value.hh")

# Token boundaries need not be aligned to uint64_t. Use the library's
# existing memcpy path for those loads on x86 too.
file(READ "${KENLM}/util/murmur_hash.cc" ken_original)
string(REPLACE "#if defined(__arm) || defined(__arm__)" "#if 1"
       ken_aligned "${ken_original}")
if(ken_original STREQUAL ken_aligned)
  message(FATAL_ERROR "Expected the portable token loads of KenLM 0.3.0")
endif()
file(CONFIGURE OUTPUT "${ken_private}/util/murmur_hash.cc"
     CONTENT "@ken_aligned@" @ONLY)

# The serialized bigram table can start at 4 mod 8 after the vocabulary.
# Keep the 16-byte record and its offsets, using the same 4-byte packing
# as KenLM's other probing entries. GetKey returns its uint64_t by value.
file(READ "${KENLM}/lm/value.hh" ken_original)
set(ken_entry "  struct ProbingEntry {\n    typedef uint64_t Key;\n    typedef Weights Value;\n    uint64_t key;\n    ProbBackoff value;\n    uint64_t GetKey() const { return key; }\n  };")
string(REPLACE "${ken_entry}" "#pragma pack(push, 4)\n${ken_entry}\n#pragma pack(pop)"
       ken_aligned "${ken_original}")
if(ken_original STREQUAL ken_aligned)
  message(FATAL_ERROR "Expected the BackoffValue entry of KenLM 0.3.0")
endif()
file(CONFIGURE OUTPUT "${ken_private}/lm/value.hh" CONTENT "@ken_aligned@" @ONLY)
set(KENLM "${ken_private}")
