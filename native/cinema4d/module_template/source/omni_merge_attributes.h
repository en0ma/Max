#pragma once
namespace omni::external::modeling {
// Match authored data by transformed point and oriented corner, independent
// of the numbering and cyclic face shifts chosen by Join and Split.
class MergeAttributes {
    using Capture=TaggedTriangulation;
    using Tag=Capture::Tag;
    using Row=std::vector<double>;
    std::vector<Tag> layout;
    bool initialized=false;
    std::vector<Row> points,faces;
    bool compatible(const std::vector<Tag>& tags)const{
        if(tags.size()!=layout.size())return false;
        for(std::size_t i=0;i<tags.size();++i)
            if(tags[i].type!=layout[i].type||tags[i].name!=layout[i].name||tags[i].phong!=layout[i].phong)return false;
        return true;
    }
public:
    bool append(PolygonObject* mesh,const Matrix& matrix,const std::vector<std::int32_t>* subset=nullptr){
        std::vector<Tag> tags;
        if(!Capture::capture(mesh,tags)||!mesh->GetPhongBreak()||mesh->GetPhongBreak()->GetCount())return false;
        if(!initialized){
            for(const auto& tag:tags){
                Tag meta;
                meta.name=tag.name;meta.type=tag.type;meta.phong=tag.phong;
                layout.push_back(std::move(meta));
            }
            initialized=true;
        }
        if(!compatible(tags))return false;
        if(tags.empty())return true;
        const auto* xyz=mesh->GetPointR();
        const auto* polys=mesh->GetPolygonR();
        if(!xyz||!polys)return false;
        std::vector<Row> vertices;
        for(Int32 i=0;i<mesh->GetPointCount();++i){
            const auto p=copied(matrix*xyz[i]);
            if(!equal_vector(p,p))return false;
            Row row(p.begin(),p.end());
            for(const auto& tag:tags)if(tag.type==Tvertexmap)row.push_back(tag.weights[i]);
            vertices.push_back(std::move(row));
        }
        std::vector<bool> used(vertices.size(),!subset);
        const auto count=subset?subset->size():static_cast<std::size_t>(mesh->GetPolygonCount());
        for(std::size_t index=0;index<count;++index){
            const auto i=subset?(*subset)[index]:static_cast<Int32>(index);
            if(i<0||i>=mesh->GetPolygonCount())return false;
            const auto& f=polys[i];
            const Int32 ids[]={f.a,f.b,f.c,f.d};
            const unsigned n=f.c==f.d?3:4;
            std::array<Row,4> corners;
            for(unsigned j=0;j<n;++j){
                if(ids[j]<0||ids[j]>=mesh->GetPointCount())return false;
                used[ids[j]]=true;
                auto& row=corners[j];
                row=vertices[ids[j]];
                for(const auto& tag:tags)if(tag.type==Tuvw||tag.type==Tnormal){
                    const auto& v=tag.uv[i][j];
                    if(tag.type==Tnormal){
                        // Only translation preserves the local normal basis.
                        if(!equal_vector(copied(matrix.sqmat.v1),{1,0,0})||
                           !equal_vector(copied(matrix.sqmat.v2),{0,1,0})||
                           !equal_vector(copied(matrix.sqmat.v3),{0,0,1}))return false;
                    }else row.push_back(tag.pins[4*i+j]?1.:0.);
                    row.insert(row.end(),v.begin(),v.end());
                }
            }
            Row best;
            for(unsigned start=0;start<n;++start){
                Row candidate{static_cast<double>(n)};
                for(unsigned j=0;j<n;++j){
                    const auto& corner=corners[(j+start)%n];
                    candidate.insert(candidate.end(),corner.begin(),corner.end());
                }
                if(!start||candidate<best)best=std::move(candidate);
            }
            faces.push_back(std::move(best));
        }
        for(std::size_t i=0;i<used.size();++i)if(used[i])points.push_back(std::move(vertices[i]));
        return true;
    }
    bool matches(PolygonObject* result,const Matrix& matrix){
        MergeAttributes actual;
        if(!actual.append(result,matrix)||!compatible(actual.layout))return false;
        auto same=[](std::vector<Row>& a,std::vector<Row>& b){
            std::sort(a.begin(),a.end());std::sort(b.begin(),b.end());
            return a==b;
        };
        return same(points,actual.points)&&same(faces,actual.faces);
    }
};
}
