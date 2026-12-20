use strict;
use warnings;
use FindBin;
use lib $FindBin::Bin;
use ApacheFields qw(digest log_lines load_json);
use TinkerRequest qw(incompatible);
use Digest::SHA qw(sha1_hex);

my ($cache,$blobs)=@ARGV;
die "expected thirteenth cache\n" unless $cache;
my $issue='TINKERPOP-2769';
open my $h,'<','results/thirteenth-pairs.csv' or die $!;
my @rows=grep { /^\Q$issue\E,/ } <$h>;
die "expected one parent" unless @rows==1;
my (undef,$repo,$fields,undef,undef,$n,$parent)=split /,/,$rows[0];
die $repo unless $repo eq 'tinkerpop';
my @git=('git','-C',"$cache/$repo.git");
$ENV{GIT_NO_LAZY_FETCH}=1;
sub git {
    open my $h,'-|',@git,@_ or die $!;
    local $/;
    my $s=<$h>;
    close $h or die "@_";
    return $s;
}
sub source {
    my ($path,$sha)=@_;
    my $entry=git('ls-tree',$parent,'--',$path);
    die $entry unless $entry eq "100644 blob $sha\t$path\n";
    my $text;
    if ($blobs) {
        my ($file)=$path=~m{([^/]+)$};
        open my $f,'<:raw',"$blobs/$file" or die $!;
        local $/;
        $text=<$f>;
    } else {
        $text=git('cat-file','blob',$sha);
    }
    die $sha unless sha1_hex("blob ".length($text)."\0".$text) eq $sha;
    return $text;
}
my $request=source('gremlin-driver/src/main/java/org/apache/tinkerpop/gremlin/driver/message/RequestMessage.java',
    'dc10baf7b7a2a855597395935cf5a8287b3abe2f');
my $processor=source('gremlin-server/src/main/java/org/apache/tinkerpop/gremlin/server/op/traversal/TraversalOpProcessor.java',
    '1ac432bc886ce592b9661529569a4590dbb2b764');
die "identifier" unless $request=~/public final class RequestMessage \{.*?private final UUID requestId;.*?this\.requestId = requestId;.*?public String toString\(\).*?", requestId=" \+ requestId/s;
die "site" unless $processor=~/final RequestMessage msg = context\.getRequestMessage\(\);.*?String\.format\("A timeout occurred during traversal evaluation of \[%s\] - consider increasing the limit given to evaluationTimeout", msg\);\s+logger\.warn\(errorMessage\);/s;
my @lines;
for my $path (sort glob "$cache/jira/TINKERPOP/*.json") {
    for my $record (@{load_json($path)->{issues}}) {
        next unless $record->{key} eq $issue;
        die $issue if @lines || digest($record->{fields}) ne $fields;
        @lines=log_lines($record->{fields}{description});
    }
}
die $issue unless @lines==$n;
print "issue,parent,first_line,second_line,reject_same_object\n";
for my $i (0..$#lines) {
    for my $j ($i+1..$#lines) {
        print join(',',$issue,$parent,$i+1,$j+1,incompatible(@lines[$i,$j])),"\n";
    }
}
