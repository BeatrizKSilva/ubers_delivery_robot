// MascaraColisaoPlugin - plugin do projeto (colocado no robo, ver uber_robot.urdf.xacro).
// Coloca TODAS as colisoes do robo na categoria 0x02 e faz elas colidirem so com 0x01.
//  - 0x02 e o bit que o LiDAR (raios do Gazebo) ignora: o laser nao enxerga o proprio corpo
//    (na Etapa 1 o LiDAR via a caixa do corpo de forma aleatoria; tiramos a colisao do corpo,
//    e o robo passou a "entrar" em caixas e pacotes e ficar preso - diagnostico da Etapa 7).
//  - colide com 0x01 (chao, casas, caixas, pacotes: o padrao do Gazebo inclui esse bit);
//  - nao colide com os pedestres (categoria 0x04, ver ActorCollisionsPlugin).
#include <gazebo/common/Plugin.hh>
#include <gazebo/physics/Model.hh>
#include <gazebo/physics/Link.hh>
#include <gazebo/physics/Collision.hh>

namespace gazebo
{
class MascaraColisaoPlugin : public ModelPlugin
{
public:
  void Load(physics::ModelPtr _model, sdf::ElementPtr) override
  {
    int n = 0;
    for (const auto &l : _model->GetLinks())
      for (const auto &c : l->GetCollisions())
      {
        c->SetCategoryBits(0x02);
        c->SetCollideBits(0x01);
        ++n;
      }
    gzmsg << "[condominio] " << n << " colisoes do robo na categoria 0x02 (invisiveis ao LiDAR)\n";
  }
};
GZ_REGISTER_MODEL_PLUGIN(MascaraColisaoPlugin)
}
