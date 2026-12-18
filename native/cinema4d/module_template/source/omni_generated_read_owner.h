#pragma once
// Shared owner adapter. Each document scope supplies its own live membership
// resolver. Generated variants accept only exact compiled receiver alternatives.
#ifdef OMNI_REVIEWED_DISCOVERY_OWNER
namespace omni {
template<class Pointer,class... Types>
bool assign_discovered_receiver(std::variant<Types...>& receiver,Pointer pointer){
    if(!pointer)return false;
    if constexpr((std::is_same_v<Pointer,Types>||...)){receiver=pointer;return true;}
    else return false;
}
template<class Resolve>
native_call::Status invoke_discovered_read(const discovery_owner::Policy& review,
    const typed_wire::Request& request,BaseObject* object,BaseMaterial* material,
    bool point_family,bool polygon_family,Resolve resolve,native_call::Result& result){
    using native_call::Status;
    using discovery_owner::Receiver;
    if(!object&&!material)return Status::invalid_receiver;
    std::int32_t points=0;
    std::int32_t polygons=0,spline_count=-1;
    auto select=[&](auto& receiver){
        switch(review.receiver){
            case Receiver::object:return assign_discovered_receiver(receiver,static_cast<const BaseObject*>(object));
            case Receiver::point:{
                if(!object||!point_family)return false;
                const auto* node=static_cast<const PointObject*>(object);
                points=node->GetPointCount();
                return assign_discovered_receiver(receiver,node);
            }
            case Receiver::standard_material:
                if(!material||material->GetType()!=Mmaterial)return false;
                return assign_discovered_receiver(receiver,static_cast<const Material*>(material));
            case Receiver::instance:
                if(!object||object->GetType()!=Oinstance)return false;
                return assign_discovered_receiver(receiver,static_cast<const InstanceObject*>(object));
            case Receiver::atom:
                return assign_discovered_receiver(receiver,object?static_cast<const C4DAtom*>(object):static_cast<const C4DAtom*>(material));
            case Receiver::list_member:
                return assign_discovered_receiver(receiver,object?static_cast<const GeListNode*>(object):static_cast<const GeListNode*>(material));
            case Receiver::camera:
                if(!object||object->GetType()!=Ocamera)return false;
                return assign_discovered_receiver(receiver,static_cast<const CameraObject*>(object));
            case Receiver::line:{
                if(!object||!point_family||object->GetType()!=Oline)return false;
                const auto* node=static_cast<const LineObject*>(object);
                if(review.guard==discovery_owner::Guard::segment_buffer)spline_count=node->GetSegmentCount();
                points=node->GetPointCount();
                return assign_discovered_receiver(receiver,node);
            }
            case Receiver::spline:{
                if(!object||!point_family||object->GetType()!=Ospline)return false;
                const auto* node=static_cast<const SplineObject*>(object);
                if(review.guard==discovery_owner::Guard::segment_buffer)spline_count=node->GetSegmentCount();
                if(review.guard==discovery_owner::Guard::tangent_buffer)spline_count=node->GetTangentCount();
                points=node->GetPointCount();
                return assign_discovered_receiver(receiver,node);
            }
            case Receiver::polygon:{
                if(!object||!polygon_family)return false;
                const auto* node=static_cast<const PolygonObject*>(object);
                points=node->GetPointCount();polygons=node->GetPolygonCount();
                return assign_discovered_receiver(receiver,node);
            }
            case Receiver::material:return assign_discovered_receiver(receiver,static_cast<const BaseMaterial*>(material));
            case Receiver::list_node:return assign_discovered_receiver(receiver,object?static_cast<const BaseList2D*>(object):static_cast<const BaseList2D*>(material));
        }
        return false;
    };
    const auto args=std::span<const native_call::Scalar>(request.arguments.data(),request.count);
    Status status=Status::failed;
    if(review.value==discovery_owner::Value::real_buffer||review.value==discovery_owner::Value::index_buffer){
        ob_discovered_buffer::Receivers receiver{};
        if(!select(receiver))return Status::invalid_receiver;
        if(!discovery_owner::counted(review.guard)||!discovery_owner::arguments(review,request,points,polygons,spline_count))return Status::invalid_arguments;
        const auto live_count=review.guard==discovery_owner::Guard::point_buffer?points:
                              review.guard==discovery_owner::Guard::polygon_buffer?polygons:spline_count;
        status=ob_discovered_buffer::invoke(request.identity(),receiver,args,live_count,result);
    }else if(review.value==discovery_owner::Value::resource){
        ob_discovered_borrowed::Receivers receiver{};
        if(!select(receiver))return Status::invalid_receiver;
        if(!discovery_owner::arguments(review,request,points,polygons))return Status::invalid_arguments;
        status=ob_discovered_borrowed::invoke(request.identity(),receiver,args,resolve,result);
    }else{
        ob_discovered::Receivers receiver{};
        if(!select(receiver))return Status::invalid_receiver;
        if(!discovery_owner::arguments(review,request,points,polygons))return Status::invalid_arguments;
        status=ob_discovered::invoke(request.identity(),receiver,args,result);
    }
    if(status!=Status::ok||!discovery_owner::result(review,result))return Status::failed;
    return Status::ok;
}
}
#endif
