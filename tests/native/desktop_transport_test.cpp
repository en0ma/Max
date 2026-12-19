#include "omni_desktop_transport.h"
#include "omni_generated_desktop.h"
#include <cassert>
#include <chrono>

int main() {
    namespace d=omni::desktop;
    namespace fs=std::filesystem;
    const auto root=fs::temp_directory_path()/("omni-desktop-fixture-"+
        std::to_string(std::chrono::steady_clock::now().time_since_epoch().count()));
    fs::create_directory(root);
    struct Cleanup {fs::path root;~Cleanup(){fs::remove_all(root);}} cleanup{root};
    const std::string nonce(32,'a'),token(64,'b'),grant="OBD1 "+nonce+" "+token;
    auto make=[&](char letter){const auto path=root/("omni-"+std::string(32,letter));fs::create_directory(path);
        const auto value="OBD1 "+std::string(32,letter)+" "+token;
        assert(d::publish_file(path/"desktop.session",value));return path;};
    const auto directory=make('a');
    d::Transport transport;
    assert(transport.start(directory/"desktop.session","2027101\nC:/module/plugin.xdl64"));
    assert(!transport.start(directory/"desktop.session","2027101\nC:/module/plugin.xdl64"));
    std::string raw;
    assert(transport.poll(raw)==d::Poll::idle);
    bool wrong_thread=false;
    std::thread other([&]{std::string value;wrong_thread=transport.poll(value)==d::Poll::failed;transport.close();});
    other.join();assert(wrong_thread&&transport.running());
    std::string request(32,'\0');request.replace(0,4,"OB03");request[4]=1;request[8]=42;request[24]=7;
    assert(d::publish_file(directory/"1.request",request));
    // A request cannot execute until the bearer has claimed the session.
    assert(transport.poll(raw)==d::Poll::idle);
    assert(d::publish_file(directory/"desktop.claim",grant));
    assert(transport.poll(raw)==d::Poll::request&&raw==request);
    assert(transport.poll(raw)==d::Poll::failed); // only one in-flight request
    auto response=request;response.replace(0,4,"OR03");
    auto corrupt=response;corrupt[8]=43;assert(!transport.complete(corrupt));
    corrupt=response;corrupt[24]=8;assert(!transport.complete(corrupt));
    assert(transport.complete(response));assert(!transport.complete(response));
    assert(transport.poll(raw)==d::Poll::idle); // request 1 is never replayed
    assert(d::publish_file(directory/"desktop.stop",grant));
    assert(transport.poll(raw)==d::Poll::closed);
    transport.close();assert(!transport.running());
    assert(d::read_file(directory/"desktop.closed",raw,37)&&raw=="OBD1 "+nonce);
    d::Transport reused;assert(!reused.start(directory/"desktop.session","identity"));
    auto invalid=make('c');d::Transport bad;
    assert(bad.start(invalid/"desktop.session","identity"));
    assert(d::publish_file(invalid/"desktop.claim",grant));
    assert(bad.poll(raw)==d::Poll::failed);bad.close();
    invalid=make('d');d::Transport wrong_sequence;
    assert(wrong_sequence.start(invalid/"desktop.session","identity"));
    assert(d::publish_file(invalid/"desktop.claim","OBD1 "+std::string(32,'d')+" "+token));
    request[4]=2;assert(d::publish_file(invalid/"1.request",request));
    assert(wrong_sequence.poll(raw)==d::Poll::failed);wrong_sequence.close();
    assert(d::object_type("Ocube")&&!d::object_type("Omgplain"));
    assert(d::find("ob:00000000000000000000000000000000")==nullptr);
    assert(std::size(d::policies)==21);
}
