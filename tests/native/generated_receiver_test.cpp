#include "omni_discovery_owner_policy.h"
#include <cassert>

enum {Ospline=1,Ocamera,Oinstance,Oline,Mmaterial};
struct C4DAtom {};
struct GeListNode : C4DAtom {};
struct BaseList2D : GeListNode {};
struct BaseMaterial : BaseList2D {int type=0;int GetType()const{return type;}};
struct Material:BaseMaterial {Material(){type=Mmaterial;}};
struct BaseObject : BaseList2D {int type=0;int GetType()const{return type;}};
struct PointObject : BaseObject {int GetPointCount()const{return 2;}};
struct PolygonObject : PointObject {int GetPolygonCount()const{return 1;}};
struct LineObject : PointObject {LineObject(){type=Oline;}int GetSegmentCount()const{return 1;}};
struct SplineObject : PointObject {
    SplineObject(){type=Ospline;}
    int GetTangentCount()const{return 2;}
    int GetSegmentCount()const{return 1;}
};
struct InstanceObject : BaseObject {InstanceObject(){type=Oinstance;}};
struct CameraObject : BaseObject {CameraObject(){type=Ocamera;}};

namespace ob_discovered {
using namespace omni::native_call;
using Receivers=std::variant<const C4DAtom*,const Material*,const CameraObject*,const SplineObject*,const InstanceObject*,const GeListNode*>;
inline Status invoke(std::string_view,const Receivers& receiver,std::span<const Scalar>,Result& out){
    out=std::array<std::int32_t,1>{std::holds_alternative<const CameraObject*>(receiver)?1:2};
    return Status::ok;
}
}
namespace ob_discovered_buffer {
using Receivers=std::variant<const PointObject*,const SplineObject*,const LineObject*>;
inline auto invoke(std::string_view,const Receivers&,std::span<const omni::native_call::Scalar>,int count,omni::native_call::Result& result){
    if(count==1)result=omni::native_call::IndexBuffer{{2,1}};
    else result=omni::native_call::RealBuffer{{1,2,3,4,5,6}};
    return omni::native_call::Status::ok;
}
}
namespace ob_discovered_borrowed {
using Receivers=std::variant<const PointObject*>;
template<class... Args> auto invoke(Args&&...){return omni::native_call::Status::failed;}
}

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
    Material standard;
    BaseMaterial other;
    policy.receiver=Receiver::standard_material;
    assert(invoke_discovered_read(policy,request,nullptr,&standard,false,false,nullptr,result)==Status::ok);
    assert(invoke_discovered_read(policy,request,nullptr,&other,false,false,nullptr,result)==Status::invalid_receiver);
    InstanceObject instance;
    policy.receiver=Receiver::instance;
    assert(read(&instance,false)==Status::ok);
    assert(read(&camera,false)==Status::invalid_receiver);
    policy.receiver=Receiver::atom;
    assert(read(&camera,false)==Status::ok);
    assert(invoke_discovered_read(policy,request,nullptr,&other,false,false,nullptr,result)==Status::ok);
    policy.receiver=Receiver::list_member;
    assert(read(&camera,false)==Status::ok);
    assert(read(nullptr,false)==Status::invalid_receiver);
    policy.receiver=Receiver::spline;
    policy.guard=Guard::point_index;
    request.count=1;
    request.arguments[0]=1;
    assert(read(&camera,true)==Status::invalid_receiver);
    assert(read(&spline,false)==Status::invalid_receiver);
    assert(read(&spline,true)==Status::ok);
    request.arguments[0]=2;
    assert(read(&spline,true)==Status::invalid_arguments);
    policy.guard=Guard::segment_buffer;
    policy.value=Value::index_buffer;
    policy.components=2;
    policy.argument_count=request.count=2;
    policy.argument_limits[0]={Value::integer,1,0,100};
    policy.argument_limits[1]={Value::integer,1,1,100};
    request.arguments[0]=0;
    request.arguments[1]=1;
    assert(read(&spline,true)==Status::ok);
    request.arguments[0]=1;
    assert(read(&spline,true)==Status::invalid_arguments);
    policy.receiver=Receiver::line;
    LineObject line;
    assert(read(&line,true)==Status::invalid_arguments);
    request.arguments[0]=0;
    assert(read(&line,true)==Status::ok);
    assert(read(&line,false)==Status::invalid_receiver);
    assert(read(&spline,true)==Status::invalid_receiver);
    policy.receiver=Receiver::spline;
    request.arguments[0]=1;
    policy.guard=Guard::tangent_buffer;
    policy.components=6;
    policy.value=Value::real_buffer;
    policy.result_maximum=6;
    assert(read(&spline,true)==Status::ok);
    request.arguments[0]=2;
    assert(read(&spline,true)==Status::invalid_arguments);
}
