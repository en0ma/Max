#include "omni_discovery_owner_policy.h"
#include <cassert>

enum {Ospline=1,Ocamera};
struct BaseList2D {};
struct BaseMaterial : BaseList2D {};
struct BaseObject : BaseList2D {int type=0;int GetType()const{return type;}};
struct PointObject : BaseObject {int GetPointCount()const{return 2;}};
struct PolygonObject : PointObject {int GetPolygonCount()const{return 1;}};
struct SplineObject : PointObject {SplineObject(){type=Ospline;}};
struct CameraObject : BaseObject {CameraObject(){type=Ocamera;}};

namespace ob_discovered {
using namespace omni::native_call;
using Receivers=std::variant<const CameraObject*,const SplineObject*>;
inline Status invoke(std::string_view,const Receivers& receiver,std::span<const Scalar>,Result& out){
    out=std::array<std::int32_t,1>{std::holds_alternative<const CameraObject*>(receiver)?1:2};
    return Status::ok;
}
}
namespace ob_discovered_buffer {
using Receivers=std::variant<const PointObject*>;
template<class... Args> auto invoke(Args&&...){return omni::native_call::Status::failed;}
}
namespace ob_discovered_borrowed=ob_discovered_buffer;
#define OMNI_REVIEWED_DISCOVERY_OWNER
#include "omni_generated_read_owner.h"

int main(){
    using namespace omni;
    using namespace discovery_owner;
    using native_call::Status;
    CameraObject camera;
    SplineObject spline;
    typed_wire::Request request;
    native_call::Result result;
    Policy policy{"",Receiver::camera,Guard::none,Value::integer,1,0,100,1,2};
    auto read=[&](BaseObject* node,bool point){
        return invoke_discovered_read(policy,request,node,nullptr,point,false,nullptr,result);
    };
    assert(read(&camera,false)==Status::ok);
    assert(read(&spline,true)==Status::invalid_receiver);
    policy.receiver=Receiver::spline;
    policy.guard=Guard::point_index;
    request.count=1;
    request.arguments[0]=1;
    assert(read(&camera,true)==Status::invalid_receiver);
    assert(read(&spline,false)==Status::invalid_receiver);
    assert(read(&spline,true)==Status::ok);
    request.arguments[0]=2;
    assert(read(&spline,true)==Status::invalid_arguments);
}
