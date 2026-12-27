# CPU-only Darwin build. Keep ELF link flags and Linux library paths out of it.
if(NILC_CUDA)
  message(FATAL_ERROR "CUDA is supported on Linux only. Configure with -DNILC_CUDA=OFF.")
endif()
if(CMAKE_CXX_COMPILER_ID STREQUAL "AppleClang")
  # Apple's driver requires the frontend option and an external OpenMP runtime.
  find_path(omp_include omp.h REQUIRED)
  find_library(omp_library omp REQUIRED)
  add_library(OpenMP::OpenMP_CXX UNKNOWN IMPORTED)
  set_target_properties(OpenMP::OpenMP_CXX PROPERTIES
    IMPORTED_LOCATION "${omp_library}"
    INTERFACE_INCLUDE_DIRECTORIES "${omp_include}"
    INTERFACE_COMPILE_OPTIONS "SHELL:-Xclang -fopenmp")
else()
  find_package(OpenMP REQUIRED)
endif()
find_package(ICU REQUIRED COMPONENTS uc)
find_path(pcre_include pcre2.h REQUIRED)
find_library(pcre_library pcre2-8 REQUIRED)
find_path(json_include json-c/json.h REQUIRED)
find_library(json_library json-c REQUIRED)
# Both libraries must come from the same distribution as the headers.
foreach(lib IN ITEMS parquet arrow)
  find_file(${lib}_dylib NAMES lib${lib}.2100.dylib
    PATHS "${ARROW_HOME}" NO_DEFAULT_PATH NO_CACHE REQUIRED)
endforeach()
set(nilc_arrow "${parquet_dylib}" "${arrow_dylib}")
set(nilc_icu ICU::uc)
set(nilc_json "${json_library}")
set(nilc_pcre "${pcre_library}")
# Use Netlib LP64. Accelerate gives different LSA projections for some
# nearly dependent prefixes at the 300-sentence boundary.
foreach(lib IN ITEMS lapack blas)
  find_file(${lib}_dylib NAMES lib${lib}.dylib
    PATHS "${NETLIB}" NO_DEFAULT_PATH NO_CACHE REQUIRED)
  list(APPEND nilc_linalg "${${lib}_dylib}")
endforeach()
if(CMAKE_CXX_COMPILER_ID STREQUAL "AppleClang")
  set(nilc_simd -Xclang -fopenmp-simd)
endif()
