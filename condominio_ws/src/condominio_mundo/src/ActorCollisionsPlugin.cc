/*
 * Copyright (C) 2018 Open Source Robotics Foundation
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 *
*/

#include <ignition/math/Vector3.hh>

#include <gazebo/physics/Actor.hh>
#include <gazebo/physics/BoxShape.hh>
#include <gazebo/physics/Collision.hh>
#include <gazebo/physics/Link.hh>
#include <gazebo/physics/World.hh>
#include <gazebo/physics/Model.hh>
#include <gazebo/common/Events.hh>
#include "ActorCollisionsPlugin.hh"

using namespace gazebo;
GZ_REGISTER_MODEL_PLUGIN(ActorCollisionsPlugin)


/////////////////////////////////////////////////
ActorCollisionsPlugin::ActorCollisionsPlugin()
{
}

/////////////////////////////////////////////////
void ActorCollisionsPlugin::Load(physics::ModelPtr _model, sdf::ElementPtr _sdf)
{
  // Get a pointer to the actor
  auto actor = boost::dynamic_pointer_cast<physics::Actor>(_model);

  // Map of collision scaling factors
  std::map<std::string, ignition::math::Vector3d> scaling;
  std::map<std::string, ignition::math::Pose3d> offsets;

  // Read in the collision scaling factors, if present
  if (_sdf->HasElement("scaling"))
  {
    auto elem = _sdf->GetElement("scaling");
    while (elem)
    {
      if (!elem->HasAttribute("collision"))
      {
        gzwarn << "Skipping element without collision attribute" << std::endl;
        elem = elem->GetNextElement("scaling");
        continue;
      }
      auto name = elem->Get<std::string>("collision");

      if (elem->HasAttribute("scale"))
      {
        auto scale = elem->Get<ignition::math::Vector3d>("scale");
        scaling[name] = scale;
      }

      if (elem->HasAttribute("pose"))
      {
        auto pose = elem->Get<ignition::math::Pose3d>("pose");
        offsets[name] = pose;
      }
      elem = elem->GetNextElement("scaling");
    }
  }

  for (const auto &link : actor->GetLinks())
  {
    // Init the links, which in turn enables collisions
    link->Init();

    if (scaling.empty())
      continue;

    // Process all the collisions in all the links
    for (const auto &collision : link->GetCollisions())
    {
      // [condominio] mascara de colisao: categoria 0x04 e nao "colide" com ninguem (0x00).
      // O LiDAR (raios) continua enxergando; o robo (0x01, ver OnUpdate) nao encosta mais.
      collision->SetCategoryBits(0x04);   // 0x02 e o bit dos sensores (GZ_SENSOR_COLLIDE): com ele o LiDAR nao via (testado)
      collision->SetCollideBits(0x00);
      auto name = collision->GetName();

      if (scaling.find(name) != scaling.end())
      {
        auto boxShape = boost::dynamic_pointer_cast<gazebo::physics::BoxShape>(
            collision->GetShape());

        // Make sure we have a box shape.
        if (boxShape)
          boxShape->SetSize(boxShape->Size() * scaling[name]);
      }

      if (offsets.find(name) != offsets.end())
      {
        collision->SetInitialRelativePose(
            offsets[name] + collision->InitialRelativePose());
      }
    }
  }

  // [condominio] quando o robo aparecer no mundo, poe as colisoes dele na categoria 0x01
  // (colide com 0x01 = chao, casas...), assim ele nao encosta nos pedestres (0x04).
  this->world = _model->GetWorld();
  this->conexao = event::Events::ConnectWorldUpdateBegin(
      std::bind(&ActorCollisionsPlugin::OnUpdate, this));
}

void ActorCollisionsPlugin::OnUpdate()
{
  if (this->feito) return;
  if (++this->contador % 500 != 0) return;              // verifica ~1 vez por segundo
  auto robo = this->world->ModelByName("uber_robot");
  if (!robo) return;
  for (const auto &l : robo->GetLinks())
    for (const auto &col : l->GetCollisions())
    {
      col->SetCategoryBits(0x01);
      col->SetCollideBits(0x01);
    }
  gzmsg << "[condominio] colisoes do robo na categoria 0x01 (nao encostam nos pedestres)\n";
  this->feito = true;
}
