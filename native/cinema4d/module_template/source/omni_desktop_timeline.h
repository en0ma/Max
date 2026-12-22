#pragma once
#include <cmath>
#include "omni_native_call.h"
namespace omni::desktop {
// Preview is an evaluated phase. Keep authoring/save unavailable even when
// the user seeks back to frame zero; reconnect to establish a fresh baseline.
struct Preview {
    bool sampled=false;
    bool permits(bool write,bool seek=false)const{return !sampled||!write||seek;}
};
inline bool preview_time(double seconds,int fps,double minimum,double maximum,bool playing){
    if(playing||fps<1||fps>240||!std::isfinite(seconds)||!std::isfinite(minimum)||!std::isfinite(maximum)||
       minimum>maximum||seconds<minimum||seconds>maximum)return false;
    const double frame=seconds*fps;
    return frame>=0&&frame<=240&&std::abs(frame-std::round(frame))<=1e-7;
}
template<class Enter,class Seek,class Evaluate,class Validate,class Publish>
native_call::Status seek_preview(Preview& state,double seconds,int fps,double minimum,double maximum,bool playing,
                                Enter enter,Seek seek,Evaluate evaluate,Validate validate,Publish publish){
    using native_call::Status;
    if(!preview_time(seconds,fps,minimum,maximum,playing))return Status::invalid_arguments;
    state.sampled=true;enter();
    if(!seek()||!validate()||!evaluate()||!validate())return Status::failed;
    publish();return Status::ok;
}
}
