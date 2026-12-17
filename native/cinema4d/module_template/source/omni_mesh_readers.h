#pragma once
namespace omni::external::mesh_readers {
inline bool handles(Method m){
    return m==Method::mesh_normal_slice||m==Method::spline_segment_slice||m==Method::spline_tangent_slice||m==Method::mesh_weight_slice||
        m==Method::mesh_uv_slice||m==Method::mesh_selection_slice||m==Method::mesh_point_count||m==Method::mesh_face_count||
        m==Method::mesh_point_slice||m==Method::mesh_face_slice||m==Method::mesh_group_slice;
}
inline Status invoke(const Scope& scope,Method method,const typed_wire::Request& r,Result& out,BaseTag* requested=nullptr){
    const auto* entry=scope.get(r.receiver);
    if(!entry||!entry->object||!entry->object->IsInstanceOf(Opoint))return Status::invalid_receiver;
    if(method==Method::spline_segment_slice||method==Method::spline_tangent_slice){
        if(entry->object->GetType()!=Ospline)return Status::invalid_receiver;
        if(r.count!=2||!valid_arg<Int32>(r.arguments[0])||!valid_arg<Int32>(r.arguments[1]))return Status::invalid_arguments;
        auto* spline=static_cast<const SplineObject*>(entry->object);
        const auto offset=std::get<Int32>(r.arguments[0]),count=std::get<Int32>(r.arguments[1]);
        const bool segments=method==Method::spline_segment_slice;
        const auto live=segments?spline->GetSegmentCount():spline->GetTangentCount();
        if(offset<0||offset>live||count<1||count>live-offset||
           static_cast<std::size_t>(count)>native_call::bulk_limit/(segments?2:6))return Status::invalid_arguments;
        if(segments){
            const auto* p=spline->GetSegmentR();
            if(!p)return Status::failed;
            native_call::IndexBuffer buffer;
            for(Int32 i=offset;i<offset+count;++i){
                if(p[i].cnt<0||p[i].cnt>spline->GetPointCount())return Status::failed;
                buffer.values.push_back(p[i].cnt);
                buffer.values.push_back(p[i].closed?1:0);
            }
            out=std::move(buffer);
        }else{
            const auto* p=spline->GetTangentR();
            if(!p)return Status::failed;
            native_call::RealBuffer buffer;
            for(Int32 i=offset;i<offset+count;++i)for(const auto& v:{p[i].vl,p[i].vr})
                for(auto x:copied(v))buffer.values.push_back(x);
            if(!native_call::valid_buffer(buffer))return Status::failed;
            out=std::move(buffer);
        }
        return Status::ok;
    }
    const bool point=method==Method::mesh_point_slice||method==Method::mesh_point_count;
    if(!point&&!entry->object->IsInstanceOf(Opolygon))return Status::invalid_receiver;
    auto* points=static_cast<PointObject*>(entry->object);
    auto* polygons=point?nullptr:static_cast<PolygonObject*>(entry->object);
    if(method==Method::mesh_selection_slice){
        if(r.count!=3||!valid_arg<Int32>(r.arguments[0])||!valid_arg<Int32>(r.arguments[1])||
           !valid_arg<Int32>(r.arguments[2]))return Status::invalid_arguments;
        std::vector<std::int32_t> selected;
        native_call::IndexBuffer page;
        if(!modeling::current_indices(polygons,std::get<Int32>(r.arguments[0]),selected)||
           !modeling::selection_page(selected,std::get<Int32>(r.arguments[1]),std::get<Int32>(r.arguments[2]),page))
            return Status::invalid_arguments;
        out=std::move(page);
        return Status::ok;
    }
    const auto live=(point||method==Method::mesh_weight_slice)?points->GetPointCount():polygons->GetPolygonCount();
    if(live<0)return Status::invalid_arguments;
    if(method==Method::mesh_point_count||method==Method::mesh_face_count){
        if(r.count)return Status::invalid_arguments;
        out=std::array<std::int32_t,1>{live};return Status::ok;
    }
    if(r.count!=2||!valid_arg<std::int32_t>(r.arguments[0])||!valid_arg<std::int32_t>(r.arguments[1]))return Status::invalid_arguments;
    const auto offset=std::get<std::int32_t>(r.arguments[0]);
    const auto count=std::get<std::int32_t>(r.arguments[1]);
    const std::size_t width=(method==Method::mesh_uv_slice||method==Method::mesh_normal_slice)?12:point?3:method==Method::mesh_face_slice?4:1;
    if(offset<0||offset>live||count<1||count>live-offset||static_cast<std::size_t>(count)>native_call::bulk_limit/width)return Status::invalid_arguments;
    if(method==Method::mesh_weight_slice){
        auto* tag=static_cast<VertexMapTag*>(modeling::attribute_tag(polygons->GetFirstTag(),Tvertexmap,requested));
        if(!tag||tag->GetDataCount()!=live)return Status::invalid_arguments;
        const auto* data=tag->GetDataAddressR();
        if(!data)return Status::failed;
        native_call::RealBuffer page;
        page.values.assign(data+offset,data+offset+count);
        if(!native_call::valid_buffer(page))return Status::failed;
        out=std::move(page);return Status::ok;
    }
    if(method==Method::mesh_normal_slice){
        auto* tag=static_cast<NormalTag*>(modeling::attribute_tag(polygons->GetFirstTag(),Tnormal,requested));
        if(!tag||tag->GetDataCount()!=live)return Status::invalid_arguments;
        const auto handle=tag->GetDataAddressR();
        if(!handle)return Status::failed;
        native_call::RealBuffer page;
        for(Int32 i=offset;i<offset+count;++i){
            NormalStruct corners;
            NormalTag::Get(handle,i,corners);
            for(const auto& corner:{corners.a,corners.b,corners.c,corners.d})
                for(auto x:copied(corner))page.values.push_back(x);
        }
        if(!native_call::valid_buffer(page))return Status::failed;
        out=std::move(page);return Status::ok;
    }
    if(method==Method::mesh_uv_slice){
        auto* tag=static_cast<UVWTag*>(modeling::attribute_tag(polygons->GetFirstTag(),Tuvw,requested));
        if(!tag||tag->GetDataCount()!=live)return Status::invalid_arguments;
        const auto handle=tag->GetDataAddressR();
        if(!handle)return Status::failed;
        native_call::RealBuffer page;
        for(Int32 i=offset;i<offset+count;++i){
            UVWStruct uv;
            UVWTag::Get(handle,i,uv);
            for(const auto& corner:{uv.a,uv.b,uv.c,uv.d})
                for(auto value:copied(corner))page.values.push_back(value);
        }
        if(!native_call::valid_buffer(page))return Status::failed;
        out=std::move(page);return Status::ok;
    }
    if(point){
        const auto* array=points->GetPointR();
        if(!array)return Status::failed;
        native_call::RealBuffer copied;
        copied.values.reserve(static_cast<std::size_t>(count)*3);
        for(Int32 i=offset;i<offset+count;++i)
            for(auto x:{array[i].x,array[i].y,array[i].z})copied.values.push_back(x);
        if(!native_call::valid_buffer(copied))return Status::failed;
        out=std::move(copied);return Status::ok;
    }
    native_call::IndexBuffer copied;
    copied.values.reserve(static_cast<std::size_t>(count)*width);
    if(method==Method::mesh_face_slice){
        const auto* array=polygons->GetPolygonR();
        const auto point_count=polygons->GetPointCount();
        if(!array||point_count<0)return Status::failed;
        for(Int32 i=offset;i<offset+count;++i){
            for(auto x:{array[i].a,array[i].b,array[i].c,array[i].d}){
                if(x<0||x>=point_count)return Status::failed;
                copied.values.push_back(x);
            }
        }
    }else{
        std::vector<Int32> groups;
        if(!mesh_topology::groups(polygons,groups)||groups.size()!=static_cast<std::size_t>(live))return Status::failed;
        copied.values.insert(copied.values.end(),groups.begin()+offset,groups.begin()+offset+count);
    }
    if(!native_call::valid_buffer(copied))return Status::failed;
    out=std::move(copied);return Status::ok;
}
}
