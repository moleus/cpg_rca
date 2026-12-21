use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use ExceptionHeaders qw(headers);
use Test::More;
use Digest::SHA qw(sha256_hex);
use Encode qw(encode_utf8);

my $msg="Count indices > size \x{0431}";
my $err='java.lang.RuntimeException';
my $d=sha256_hex(encode_utf8($msg));
my $body="$err: $msg";
is_deeply([headers("  Caused by: $body \r\n\tCaused by: $body\n$body")],
    ["$err,bare,$d,1","$err,cause,$d,2"]);
is_deeply([headers("Suppressed: $body")],["$err,suppressed,$d,1"]);
is_deeply([headers("Exception in thread \"t-1\" java.lang.Error: $msg")],["java.lang.Error,thread,$d,1"]);
is_deeply([headers("org.example.Test\$MyException: $msg")],["org.example.Test\$MyException,bare,$d,1"]);
is_deeply([headers("java.lang.Exception: $msg\nnext")],["java.lang.Exception,bare,$d,1"]);
for my $skip ("",$err,"$err:   ","INFO $body","at $body","foo: $body","RuntimeException: $msg",
              "Caused by: $err\n    at pkg.C.f(C.java:1)","org.a.Model: $msg", undef) {
    is_deeply([headers($skip)],[]);
}
done_testing;
