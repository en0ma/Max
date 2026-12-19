#pragma once
#include <array>
#include <string_view>
namespace omni::public_commands {
struct Declaration { std::string_view name; std::string_view id; };
inline constexpr std::array<Declaration,0> declarations{};
}
