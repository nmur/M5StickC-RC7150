#pragma once

#include <cassert>
#include <string>
#include <vector>

enum { LOW, HIGH, OUTPUT };
std::vector<int> writes[49];
void digitalWrite(int pin, int level) { writes[pin].push_back(level); }
void pinMode(int, int) {}
void delay(int) {}
struct {
    void begin(int) {}
    void println(const char *) {}
    void printf(const char *, ...) {}
} Serial;

struct String : std::string {
    using std::string::string;
    using std::string::operator=;
    std::string substring(size_t start, size_t end = npos) const {
        return substr(start, end - start);
    }
};
