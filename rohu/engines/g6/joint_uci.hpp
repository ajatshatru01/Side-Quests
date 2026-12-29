#pragma once
#include "search.hpp"
namespace joint {
void identify();
bool configure(const std::string& name, int value);
void play(rohu::Board& board, rohu::SearchLimits limits);
}
