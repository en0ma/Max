#include "omni_native_call.h"
#include <cassert>
#include <limits>
using namespace omni::native_call;
struct Object {
    int calls=0; VectorValue position{}; const Object* child=nullptr;
    const Object* get_child() const {return child;}
};
struct Container {};
using Receivers=std::variant<const Object*,const Container*>;
int read_vector(const Object*,double* out,std::uint32_t n) {
    assert(n==3);out[0]=1.25;out[1]=2;out[2]=3;return 1;
}
int read_int(const Container*,std::int32_t id,std::int32_t fallback,std::int32_t* out,std::uint32_t n) {
    assert(n==1);out[0]=id+fallback;return 1;
}
int read_float(const Container*,double value,double* out,std::uint32_t) {out[0]=value;return 1;}
int bad(const Object*,double* out,std::uint32_t) {out[0]=std::numeric_limits<double>::infinity();return 1;}
bool set_vector(Object* object,const VectorValue& value) {++object->calls;object->position=value;return true;}
int main() {
    const Route<Receivers> routes[]={
        {"Object::GetVector() const -> Vector",&Binding<read_vector,Object,double,3>::invoke<Receivers>},
        {"Container::GetInt(Int32,Int32) const -> Int32",&Binding<read_int,Container,std::int32_t,1,std::int32_t,std::int32_t>::invoke<Receivers>},
        {"Container::GetFloat(Float) const -> Float",&Binding<read_float,Container,double,1,double>::invoke<Receivers>},
        {"bad",&Binding<bad,Object,double,1>::invoke<Receivers>}
    };
    std::span<const Route<Receivers>> table(routes);
    Object obj;Container container;Receivers o=&obj,c=&container;
    Result result;
    auto s=routes[0].signature;
    assert(dispatch(table,s,o,{},result)==Status::ok);
    assert((std::get<std::array<double,3>>(result)[0]==1.25));
    assert(dispatch(table,s,c,{},result)==Status::invalid_receiver);
    assert(std::holds_alternative<std::monostate>(result));
    assert(dispatch(table,s,Receivers{static_cast<const Object*>(nullptr)},{},result)==Status::invalid_receiver);
    assert(dispatch(table,"unknown",o,{},result)==Status::unknown_signature);
    std::array<Scalar,2> ints{std::int32_t(3),std::int32_t(4)};
    assert(dispatch(table,routes[1].signature,c,ints,result)==Status::ok);
    assert((std::get<std::array<std::int32_t,1>>(result)[0]==7));
    ints[0]=3.0;
    assert(dispatch(table,routes[1].signature,c,ints,result)==Status::invalid_arguments);
    assert(dispatch(table,routes[1].signature,c,{},result)==Status::invalid_arguments);
    std::array<Scalar,1> nan{std::numeric_limits<double>::quiet_NaN()};
    assert(dispatch(table,routes[2].signature,c,nan,result)==Status::invalid_arguments);
    assert(dispatch(table,"bad",o,{},result)==Status::failed);
    double out[3]={9,9,9};
    assert((!copy_read<double,3>(table,s,o,{},out,2)));
    assert(out[0]==9);
    assert((copy_read<double,3>(table,s,o,{},out,3)));
    assert(out[0]==1.25);
    const Route<Receivers> duplicates[]={routes[0],routes[0]};
    assert(dispatch(std::span<const Route<Receivers>>(duplicates),s,o,{},result)==Status::failed);
    using Mutable=std::variant<Object*,Container*>;
    const WriteRoute<Mutable> writes[]={{"Object::SetVector(const Vector&) -> void",
        &WriteBinding<set_vector,Object,VectorValue>::invoke<Mutable>}};
    std::span<const WriteRoute<Mutable>> write_table(writes);
    const auto write=writes[0].signature;
    std::array<Scalar,1> vector{VectorValue{1,2,3}};
    assert(dispatch_write(write_table,write,Mutable{&container},vector)==Status::invalid_receiver);
    assert(dispatch_write(write_table,write,Mutable{&obj},{})==Status::invalid_arguments);
    assert(dispatch_write(write_table,s,Mutable{&obj},vector)==Status::unknown_signature);
    vector[0]=VectorValue{1,2,std::numeric_limits<double>::infinity()};
    assert(dispatch_write(write_table,write,Mutable{&obj},vector)==Status::invalid_arguments);
    assert(obj.calls==0);
    vector[0]=VectorValue{1,2,3};
    assert(dispatch_write(write_table,write,Mutable{&obj},vector)==Status::ok);
    assert(obj.calls==1 && obj.position[2]==3);
    const BorrowedRoute<Receivers,Object> refs[]={{"Object::GetChild() const -> const Object*",
        &BorrowedBinding<&Object::get_child,Object,Object>::invoke<Receivers>}};
    std::span<const BorrowedRoute<Receivers,Object>> ref_table(refs);
    Object child,foreign;
    auto resolve=[&](const Object* value,std::uint32_t& id) {
        if(value!=&child)return false;
        id=42;return true;
    };
    std::uint32_t id=9;
    assert(dispatch_borrowed(ref_table,refs[0].signature,o,resolve,id)==Status::ok && id==0);
    obj.child=&child;
    assert(dispatch_borrowed(ref_table,refs[0].signature,o,resolve,id)==Status::ok && id==42);
    obj.child=&foreign;
    assert(dispatch_borrowed(ref_table,refs[0].signature,o,resolve,id)==Status::failed && id==0);
    assert(dispatch_borrowed(ref_table,refs[0].signature,c,resolve,id)==Status::invalid_receiver && id==0);
}
