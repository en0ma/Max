// Disposable fixture process. No Cinema 4D or network connection.
#include "omni_scratch_wire.h"
#include <iostream>
struct Fixture {
    omni::Value value=omni::vector_value(200,200,200);
    omni::Value previous{};
    bool read(omni::Value& v) { v=value; return true; }
    bool begin() { previous=value; return true; }
    bool write(const omni::Value& v) { value=v; return true; }
    bool finish() { return true; }
    bool undo() { value=previous; return true; }
};
int main() {
    Fixture fixture;
    omni::wire::ScratchEndpoint<Fixture> endpoint(fixture);
    for(unsigned i=0;i<1024;++i) {
        omni::wire::Request request{};
        std::cin.read(reinterpret_cast<char*>(request.data()),request.size());
        if(std::cin.gcount()==0 && std::cin.eof()) return 0;
        if(std::cin.gcount()!=static_cast<std::streamsize>(request.size())) return 2;
        const auto result=endpoint.dispatch(request);
        std::cout.write(reinterpret_cast<const char*>(result.data()),result.size());
        std::cout.flush();
        if(!std::cout) return 3;
    }
    return 0;
}
