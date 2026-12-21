use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use MIME::Base64 qw(encode_base64);
use Digest::SHA qw(sha1_hex);

my $mode=shift//'';
my $root=shift//'';
die "expected emit or verify and project mirror" unless $mode=~/^(emit|verify)$/ && -d $root && !@ARGV;
$ENV{GIT_NO_LAZY_FETCH}=1;
$ENV{GIT_NO_REPLACE_OBJECTS}=1;
sub git {
    open my $h,'-|','git','-C',$root,@_ or die $!;
    local $/;
    my $v=<$h>;
    close $h or die "@_ failed";
    return $v;
}
my $output='whole/results/empty-accumulator.tsv';
my $results=$mode eq 'verify'?index_by($output,qw(issue id)):{};
my $base='whole/results/failure-signals';
my @matches;
for my $w (qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth)) {
    my $ranks=index_by("$base/$w.csv",qw(issue base));
    for my $r (rows("$base/$w-matches.tsv")) {
        next unless $r->{negative_end};
        my $k=$r->{issue};
        die "unexpected intake" unless $r->{wave} eq $w && $ranks->{"$k/initialized"}{repo} eq 'oodt'
            && $ranks->{"$k/initialized"}{after} eq 'negative_end';
        push @matches,$r;
    }
}
my $trees=index_by('results/fifteenth-census.csv','issue');
my %top;
for my $r (@matches) {
    my ($k,$id)=@$r{qw(issue id)};
    my $t=$trees->{$k};
    die $k unless $t->{repo} eq 'oodt' && $r->{method}=~m{^([a-zA-Z0-9._/-]+\.java):(\d+)-(\d+) [\w\$]+$};
    my ($file,$lo,$hi)=($1,$2,$3);
    die "$k tree" unless git('rev-parse',"$t->{parent}^{tree}") eq "$t->{tree}\n";
    my $sha=git('rev-parse',"$t->{parent}:$file");
    chomp $sha;
    my $src=git('cat-file','blob',$sha);
    die $file unless sha1_hex("blob ".length($src)."\0".$src) eq $sha;
    if ($mode eq 'emit') {
        print join("\t",$k,$id,$lo,$hi,encode_base64($src,'')),"\n";
        next;
    }
    my $out=delete $results->{"$k/$id"} or die "missing $k $id";
    die "invalid $k $id" unless $out->{score}=~/^[01]$/;
    push @{$top{$k}},$r if $out->{score};
    print join(',', $k,$id,$sha,$lo,$hi,$out->{score},$r->{edited}),"\n";
}
die "unexpected matches" if keys %$results || @matches!=6;
if ($mode eq 'verify') {
    for my $k (sort keys %top) {
        my $edits=grep {$_->{edited}} @{$top{$k}};
        print "$k promoted=",scalar(@{$top{$k}})," edits=$edits\n";
    }
}
