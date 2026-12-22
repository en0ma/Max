#pragma once
namespace omni::external {
// Two distinct defaults distinguish an absent attribute from a real zero or false.
template<class T,class Node>
bool graph_pair(const Node& node,T a,T b,T& value){
    auto first=node.template GetDefaultValue<T>(a);
    auto second=node.template GetDefaultValue<T>(b);
    if(first==maxon::FAILED||second==maxon::FAILED||first.GetValue()!=second.GetValue())return false;
    value=first.GetValue();
    return true;
}
template<class T,class Node>
bool graph_scalar(const Node& node,T a,T b,double& value){
    T result{};
    if(!graph_pair(node,a,b,result))return false;
    value=static_cast<double>(result);
    return true;
}
}
