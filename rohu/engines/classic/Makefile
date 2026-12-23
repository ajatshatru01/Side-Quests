CXX      ?= g++
CXXFLAGS ?= -std=c++17 -O3 -Wall -Wextra -Wpedantic -Isrc
LDFLAGS  ?= -O3

ifneq ($(OS),Windows_NT)
CXXFLAGS += -pthread
LDFLAGS += -pthread
endif

TARGET   := rohu.exe
SRCS     := src/main.cpp \
            src/attacks.cpp \
            src/zobrist.cpp \
            src/board.cpp \
            src/movegen.cpp \
            src/eval.cpp \
            src/fragility.cpp \
            src/tt.cpp \
            src/search.cpp \
            src/datagen.cpp \
            src/perft.cpp \
            src/uci.cpp

OBJS     := $(SRCS:.cpp=.o)

.PHONY: all clean debug perft

all: $(TARGET)

$(TARGET): $(OBJS)
	$(CXX) $(OBJS) -o $(TARGET) $(LDFLAGS)

src/%.o: src/%.cpp
	$(CXX) $(CXXFLAGS) -MMD -MP -c $< -o $@

debug: CXXFLAGS := -std=c++17 -g -O0 -Wall -Wextra -Wpedantic -Isrc -DDEBUG
debug: LDFLAGS  := -g
debug: clean all

perft: $(TARGET)
	./$(TARGET) --perft

-include $(OBJS:.o=.d)

clean:
	rm -f $(OBJS) $(OBJS:.o=.d) $(TARGET)
