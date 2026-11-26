cmake_minimum_required(VERSION 3.8)
project(condominio_mundo)
find_package(ament_cmake REQUIRED)
find_package(gazebo REQUIRED)            # para compilar o plugin de colisao dos actors

# Plugin oficial de exemplo do Gazebo Classic (Apache 2.0): liga a colisao dos
# "actors" (pessoas animadas). Sem ele o LiDAR NAO enxerga os pedestres.
include_directories(${GAZEBO_INCLUDE_DIRS} src)
link_directories(${GAZEBO_LIBRARY_DIRS})
set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} ${GAZEBO_CXX_FLAGS}")
add_library(ActorCollisionsPlugin SHARED src/ActorCollisionsPlugin.cc)
target_link_libraries(ActorCollisionsPlugin ${GAZEBO_LIBRARIES})
# Plugin do projeto: faz um modelo (o Labrador) passear por uma lista de pontos.
add_library(MascaraColisaoPlugin SHARED src/MascaraColisaoPlugin.cc)
target_link_libraries(MascaraColisaoPlugin ${GAZEBO_LIBRARIES})
add_library(PasseioPlugin SHARED src/PasseioPlugin.cc)
target_link_libraries(PasseioPlugin ${GAZEBO_LIBRARIES})
install(TARGETS ActorCollisionsPlugin PasseioPlugin MascaraColisaoPlugin LIBRARY DESTINATION lib)

install(DIRECTORY models worlds launch config maps DESTINATION share/${PROJECT_NAME})
ament_package()
