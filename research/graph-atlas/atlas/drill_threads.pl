use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use ApacheFields qw(digest log_lines);
use AtlasTables qw(rows);
use DrillThreads qw(names groups);
use JSON::PP;
use Time::HiRes qw(usleep);

my ($cache)=@ARGV;
die "expected fourteenth cache" unless defined $cache;
my %need=map { $_->{issue}=>$_ } grep { $_->{repo} eq 'drill' } rows("results/fourteenth-pairs.csv");
die "population" unless keys(%need)==130;
my %observed;
for my $path (sort glob("$cache/jira/DRILL/*.json")) {
    open my $h,'-|','jq','-c','--argjson','ids',encode_json({map {$_=>1} keys %need}),
        '.issues[]|select($ids[.key])|[.key,.fields]',$path or die $!;
    while (<$h>) {
        my ($k,$fields)=@{decode_json($_)};
        die $k if exists $observed{$k} || digest($fields) ne $need{$k}{fields_sha256};
        $observed{$k}=[log_lines($fields->{description})];
        die "$k lines" unless @{$observed{$k}}==$need{$k}{logs};
    }
    close $h or die $!;
    usleep 80000;
}
die "reports" unless keys(%observed)==keys(%need);
my @git=('git','--no-lazy-fetch',"--git-dir=$cache/drill.git");
my $base='exec/java-exec/src/main/java/org/apache/drill/exec';
my @files=map { "$base/$_.java" } qw(work/foreman/Foreman work/fragment/FragmentExecutor proto/helper/QueryIdHelper);
my %source;
sub source {
    my ($sha)=@_;
    return $source{$sha} if exists $source{$sha};
    open my $h,'-|',@git,'cat-file','blob',$sha or die $!;
    local $/;
    my $text=<$h>;
    close $h or die $!;
    return $source{$sha}=$text;
}
my @columns=qw(lines tags rejected foreman fragment queries repeated same_foreman same_fragment across_roles across_fragments across_queries);
print join(',',qw(issue parent foreman_blob fragment_blob helper_blob foreman_source fragment_source),@columns),"\n";
for my $k (sort keys %need) {
    my $p=$need{$k}{parent};
    die $p unless $p=~/^[0-9a-f]{40}$/;
    open my $h,'-|',@git,'ls-tree','-r',$p,'--',@files or die $!;
    my %sha;
    while (<$h>) {
        die "$k $_" unless /^100644 blob ([0-9a-f]{40})\t(.+)$/;
        $sha{$2}=$1;
    }
    close $h or die $!;
    die "$k blobs" unless keys(%sha)==3;
    my @flags=names(map { source($_) } @sha{@files});
    my $data=groups(@flags,@{$observed{$k}});
    print join(',',$k,$p,@sha{@files},@flags,@$data{@columns}),"\n";
    usleep 50000;
}
