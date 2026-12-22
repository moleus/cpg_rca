package FileKind;
use strict;
use warnings FATAL => 'all';
use Exporter 'import';
our @EXPORT_OK=qw(kind);
sub kind {
    my ($path)=@_;
    return 'java' if $path=~/\.java$/;
    return 'native' if $path=~/\.(?:c|cc|cpp|cxx|h|hh|hpp|hxx|m|mm|rs|go)$/i;
    return 'jvm' if $path=~/\.(?:kt|kts|scala|groovy|clj|cljs)$/i;
    return 'scripts' if $path=~/\.(?:js|jsx|ts|tsx|py|rb|sh|pl|sql|php)$/i;
    return 'other';
}
1;
