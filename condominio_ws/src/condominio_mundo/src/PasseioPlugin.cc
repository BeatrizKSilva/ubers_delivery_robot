// PasseioPlugin - plugin do projeto: faz um modelo (o Labrador) andar por uma lista de pontos,
// ida e volta, virando para a direcao em que anda e esperando um pouco em cada ponta.
// As pernas nao mexem (o modelo nao e animado): para o YOLO isso nao importa, ele olha uma
// imagem por vez. Colisao na categoria 0x04 (igual aos pedestres): o LiDAR ve o cachorro,
// mas ele nao empurra nem prende o robo.
// Uso no .world, dentro do <include> ou <model>:
//   <plugin name="passeio" filename="libPasseioPlugin.so">
//     <ponto>18.6 20</ponto> <ponto>18.6 40</ponto>
//     <velocidade>0.8</velocidade> <espera>10</espera>
//   </plugin>
#include <vector>
#include <cmath>
#include <gazebo/common/Plugin.hh>
#include <gazebo/common/Events.hh>
#include <gazebo/physics/Model.hh>
#include <gazebo/physics/World.hh>
#include <gazebo/physics/Link.hh>
#include <gazebo/physics/Collision.hh>
#include <ignition/math/Pose3.hh>
#include <ignition/math/Vector2.hh>

namespace gazebo
{
class PasseioPlugin : public ModelPlugin
{
public:
  void Load(physics::ModelPtr _model, sdf::ElementPtr _sdf) override
  {
    this->modelo = _model;
    if (_sdf->HasElement("ponto"))
      for (auto e = _sdf->GetElement("ponto"); e; e = e->GetNextElement("ponto"))
        this->pontos.push_back(e->Get<ignition::math::Vector2d>());
    if (_sdf->HasElement("velocidade")) this->vel = _sdf->Get<double>("velocidade");
    if (_sdf->HasElement("espera")) this->espera = _sdf->Get<double>("espera");
    for (const auto &l : _model->GetLinks())
    {
      l->SetGravityMode(false);
      for (const auto &c : l->GetCollisions()) { c->SetCategoryBits(0x04); c->SetCollideBits(0x00); }
    }
    if (this->pontos.size() < 2) { gzerr << "[passeio] precisa de pelo menos 2 <ponto>\n"; return; }
    this->conexao = event::Events::ConnectWorldUpdateBegin(std::bind(&PasseioPlugin::Passo, this));
    gzmsg << "[passeio] " << _model->GetName() << ": " << this->pontos.size() << " pontos\n";
  }

private:
  void Passo()
  {
    double t = this->modelo->GetWorld()->SimTime().Double();
    double dt = t - this->t_ant; this->t_ant = t;
    if (dt <= 0 || dt > 0.5) return;
    auto pos = this->modelo->WorldPose().Pos();
    ignition::math::Vector2d atual(pos.X(), pos.Y());
    if (this->parado_ate > t) return;                       // esperando na ponta
    auto alvo = this->pontos[this->i];
    auto d = alvo - atual;
    double dist = d.Length();
    if (dist < 0.05)
    {
      // chegou: proximo ponto (ida e volta); nas pontas espera
      if (this->i == 0 || this->i == (int)this->pontos.size() - 1) { this->parado_ate = t + this->espera; this->dir = -this->dir; }
      this->i += this->dir;
      if (this->i < 0) this->i = 1;
      if (this->i >= (int)this->pontos.size()) this->i = (int)this->pontos.size() - 2;
      return;
    }
    double passo = std::min(dist, this->vel * dt);
    auto novo = atual + d / dist * passo;
    double yaw = std::atan2(d.Y(), d.X());
    this->modelo->SetWorldPose(ignition::math::Pose3d(novo.X(), novo.Y(), 0, 0, 0, yaw));
  }

  physics::ModelPtr modelo;
  event::ConnectionPtr conexao;
  std::vector<ignition::math::Vector2d> pontos;
  double vel = 0.8, espera = 10.0, t_ant = 0.0, parado_ate = 0.0;
  int i = 1, dir = 1;
};
GZ_REGISTER_MODEL_PLUGIN(PasseioPlugin)
}
