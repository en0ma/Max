#pragma once
namespace omni::external::geometry_storage {
enum class Kind { other, valid, invalid };
// Hidden point/polygon tags contain the arrays already independently observed
// as mesh geometry. Accept only one of each and require the live SDK count.
inline Kind count(const BaseTag* tag,Int32 expected,unsigned bit,unsigned& seen){
    if(expected<0||(seen&bit)||static_cast<const VariableTag*>(tag)->GetDataCount()!=expected||
       tag->GetFirstCTrack()||tag->GetFirstShader())return Kind::invalid;
    seen|=bit;return Kind::valid;
}
inline Kind inspect(const BaseTag* tag,Int32 points,Int32 polygons,unsigned& seen){
    const auto type=tag->GetType();
    if(type!=Tpoint&&type!=Tpolygon)return Kind::other;
    const unsigned bit=type==Tpoint?1u:2u;
    const auto expected=type==Tpoint?points:polygons;
    return count(tag,expected,bit,seen);
}
inline bool only(PolygonObject* mesh){
    unsigned seen=0;
    for(auto* tag=mesh->GetFirstTag();tag;tag=tag->GetNext())
        if(inspect(tag,mesh->GetPointCount(),mesh->GetPolygonCount(),seen)!=Kind::valid)return false;
    return true;
}
inline bool only(SplineObject* spline){
    unsigned seen=0;
    for(auto* tag=spline->GetFirstTag();tag;tag=tag->GetNext()){
        const auto type=tag->GetType();
        const auto expected=type==Tpoint?spline->GetPointCount():type==Tsegment?spline->GetSegmentCount():
            type==Ttangent?spline->GetTangentCount():-1;
        const unsigned bit=type==Tpoint?1u:type==Tsegment?2u:4u;
        if(count(tag,expected,bit,seen)!=Kind::valid)return false;
    }
    return true;
}

}
