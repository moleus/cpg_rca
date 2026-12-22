use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(index_by);
use JSON::PP qw(decode_json);
use List::Util qw(sum0);

my $files=index_by('results/nineteenth-files.csv','issue');
open my $h,'<','whole/results/native/coverage.csv' or die $!;
chomp(my $heading=<$h>);
my @cols=split /,/,$heading;
my %all;
while (<$h>) {
    chomp;
    my $j='{}';
    if (s/,"(\{.*?\})",/,{},/) {
        $j=$1;
        $j=~s/""/"/g;
    }
    my @v=split /,/,$_,-1;
    die "schema $." unless @cols==@v;
    my %r;
    @r{@cols}=@v;
    my $k=$r{issue};
    my $tree=delete $files->{$k} or die $k;
    for (qw(repo parent file_graph native)) { die "$k $_" unless $tree->{$_} eq $r{$_} }
    for (qw(graph_sha256 coverage_sha256)) { die "$k $_" unless $r{$_}=~/^[0-9a-f]{64}$/ }
    die "extensions" unless $r{extensions} eq '{}';
    my $ext=decode_json($j);
    for my $lang (keys %$ext) {
        die "$k $lang" unless $lang=~/^(go|rs|m|mm)$/ && $ext->{$lang}=~/^\d+$/;
    }
    die "$k extensions" unless sum0(values %$ext)==$r{unsupported};
    for my $name (@cols) {
        next if $name=~/^(issue|repo|parent|file_graph|extensions|coverage_sha256|graph_sha256)$/;
        die "$k $name" unless $r{$name}=~/^\d+$/;
    }
    for my $eq ([qw(native verified absent)],[qw(verified parsed unsupported)],
                [qw(parsed c cpp)],[qw(parsed unit error_roots)],[qw(calls call)],
                [qw(reads read update)],[qw(writes write update init)],
                map {my $a=$_; [$a,map {$a."_".$_} qw(lexical unique ambiguous unknown)]} qw(call read update write)) {
        my ($total,@rest)=@$eq;
        die "$k $total" unless $r{$total}==sum0(@r{@rest});
    }
    die "$k diagnostic" if $r{diagnostic_files}>$r{parsed};
    for my $scope ('all',$r{repo} eq 'trafodion'?'trafodion':'others') {
        my $t=$all{$scope}//={};
        ++$t->{parents};
        ++$t->{nonempty} if $r{native};
        $t->{$_}+=$r{$_} for grep {$r{$_}=~/^\d+$/} @cols;
        $t->{$_}+=$ext->{$_} for keys %$ext;
    }
}
close $h or die $!;
die "parents" if keys %$files;
my @out=qw(parents nonempty native verified absent c cpp go rs m mm parsed unsupported error_roots diagnostic_files function parameter local global field static unknown_decl reads writes calls call_lexical call_unique call_ambiguous call_unknown indirect_call);
print join(',', 'scope',@out),"\n";
for my $s (qw(all trafodion others)) {print join(',',$s,map {$all{$s}{$_}//0} @out),"\n"}
