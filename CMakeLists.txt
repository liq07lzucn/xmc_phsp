cmake_minimum_required(VERSION 3.10)
PROJECT(xvmc)

#-------------------------------------------------
# compiler flags
#-------------------------------------------------
# XVMC is legacy C++: gcc >= 9 rejects the "friend declaration with default
# arguments" pattern used by electron_data_inp.h / photon_data_inp.h, so
# -fpermissive is required to build it with a modern compiler.
add_definitions("-Wall -g")
add_definitions("-fpermissive")

# Release by default: XVMC is a Monte Carlo engine and an unoptimised build is
# orders of magnitude slower. Override with -DCMAKE_BUILD_TYPE=Debug.
if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release)
endif()

AUX_SOURCE_DIRECTORY(. DIR_SRCS)
SET(TEST_MATH
${DIR_SRCS}
)

ADD_EXECUTABLE(${PROJECT_NAME} ${TEST_MATH})
TARGET_LINK_LIBRARIES(${PROJECT_NAME} pthread m)

include(CheckCXXCompilerFlag)
CHECK_CXX_COMPILER_FLAG("-std=c++11" COMPILER_SUPPORTS_CXX11)
CHECK_CXX_COMPILER_FLAG("-std=c++0x" COMPILER_SUPPORTS_CXX0X)
if(COMPILER_SUPPORTS_CXX11)
    set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -std=c++11")
elseif(COMPILER_SUPPORTS_CXX0X)
    set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -std=c++0x")
else()
    message(STATUS "The compiler ${CMAKE_CXX_COMPILER} has no C++11 support. Please use a different C++ compiler.")
endif()
