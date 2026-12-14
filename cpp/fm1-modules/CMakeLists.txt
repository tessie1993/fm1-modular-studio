cmake_minimum_required(VERSION 3.16)
project(fm1_modules VERSION 0.1.0 LANGUAGES CXX C)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

add_library(fm1_modules STATIC
    src/modular_rack.cpp
)

target_include_directories(fm1_modules PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}/include
)

# Optional: wire vendored C++ DSP headers if present (DaisySP, SST, Signalsmith)
set(VENDOR_DSP "${CMAKE_CURRENT_SOURCE_DIR}/../../vendor/dsp")
if(EXISTS "${VENDOR_DSP}/signalsmith-dsp")
    target_include_directories(fm1_modules PUBLIC "${VENDOR_DSP}/signalsmith-dsp")
    target_compile_definitions(fm1_modules PUBLIC FM1_HAS_SIGNALSMITH=1)
endif()
if(EXISTS "${VENDOR_DSP}/sst-filters/include")
    target_include_directories(fm1_modules PUBLIC "${VENDOR_DSP}/sst-filters/include")
    target_compile_definitions(fm1_modules PUBLIC FM1_HAS_SST_FILTERS=1)
endif()

add_executable(fm1_modules_test src/test_rack.cpp)
target_link_libraries(fm1_modules_test PRIVATE fm1_modules)
enable_testing()
add_test(NAME rack_smoke COMMAND fm1_modules_test)
