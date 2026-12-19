use strict;
use warnings;
use FindBin;
use lib $FindBin::Bin;
use MapLifecycle qw(wrappers);
use List::Util qw(min);
use Digest::SHA qw(sha1_hex);

my ($cache,$output,@waves)=@ARGV;
die "usage: perl atlas/project_maps.pl CACHE DETAILS.tsv WAVE...\n" unless @waves;
$ENV{GIT_NO_LAZY_FETCH}=1;
open my $out,'>',$output or die "$output $!";
print $out join("\t",qw(issue wave file method line field key wrapper writes lookups target)),"\n";

sub rows {
    my ($path,$each)=@_;
    open my $h,'<',$path or die "$path $!";
    chomp(my $header=<$h>);
    my @cols=split /,/,$header;
    while (<$h>) {
        chomp;
        my @v=split /,/,$_,-1;
        die "$path line $." unless @cols==@v && !/"/;
        my %r;
        @r{@cols}=@v;
        $each->(\%r);
    }
    close $h or die $!;
}

sub blob {
    my ($repo,$parent,$file)=@_;
    die $parent unless $parent=~/^[0-9a-f]{40}$/;
    my @git=('git','-C',$repo);
    open my $rev,'-|',@git,'rev-parse','--verify',"$parent:$file" or die $!;
    chomp(my $id=<$rev> // '');
    close $rev or die "missing $parent:$file";
    open my $in,'-|',@git,'cat-file','blob',$id or die $!;
    local $/;
    my $body=<$in> // '';
    close $in or die "missing blob $id";
    die "blob mismatch $id" unless $id eq sha1_hex("blob ".length($body)."\0".$body);
    return $body;
}

print join(',',qw(issue wave repo stack_methods stack_files proposals targets prior)),"\n";
for my $wave (@waves) {
    die $wave unless $wave=~/^[a-z]+$/;
    my $root="whole/results/$wave";
    my (%cases,%parents,%frames,%proposals,%gold);
    rows("$root/eligibility.csv",sub {
        my $r=shift;
        $cases{$r->{issue}}=$r if $r->{primary}==1;
    });
    rows("results/$wave-pairs.csv",sub {
        my $r=shift;
        $parents{$r->{issue}}=$r->{parent};
    });
    rows("$root/alignment-records.csv",sub {
        my $r=shift;
        my $issue=$r->{issue};
        return unless exists $cases{$issue} && $r->{kind} eq 'stack';
        my ($file,$lo,$hi)=$r->{projection}=~/^(.+\.java):(\d+)-(\d+) / or die $r->{projection};
        $frames{$issue}{$file}{$r->{projection}}=[$lo,$hi];
    });
    for my $issue (sort keys %cases) {
        my $repo=$cases{$issue}{repo};
        for my $file (sort keys %{$frames{$issue}}) {
            my $body=blob("$cache/$wave/$repo.git",$parents{$issue},$file);
            my @spans=values %{$frames{$issue}{$file}};
            for my $span (@spans) {
                die "$issue $file @$span" unless $span->[0]>0 && $span->[0]<=$span->[1] && $span->[1]<=1+($body=~tr/\n//);
            }
            push @{$proposals{$issue}},map {[$file,@$_]} wrappers($body,\@spans);
        }
    }
    rows("$root/elements/target-distances.csv",sub {
        my $r=shift;
        return unless exists $cases{$r->{issue}};
        my ($path,$lo,$hi,$method)=$r->{method}=~/^(.+\.java):(\d+)-(\d+) (.+)$/ or die $r->{method};
        push @{$gold{$r->{issue}}},[$path,$lo,$hi,$method,$r->{prior_rank}];
    });
    for my $issue (sort keys %cases) {
        my $r=$cases{$issue};
        die "targets $issue" unless @{$gold{$issue}}==$r->{gold};
        my $prior=min(map {$_->[4]} @{$gold{$issue}});
        my ($methods,$targets)=(0,0);
        $methods+=scalar keys %$_ for values %{$frames{$issue}};
        for my $proposal (@{$proposals{$issue}}) {
            my ($file,$method,$line)=@$proposal;
            my $hit=grep {$_->[0] eq $file && $_->[1]<=$line && $_->[2]>=$line && $_->[3] eq $method} @{$gold{$issue}};
            die "ambiguous $issue $file $line" if $hit>1;
            $targets+=$hit;
            print $out join("\t",$issue,$wave,@$proposal,$hit),"\n";
        }
        print join(',',$issue,$wave,$r->{repo},$methods,scalar(keys %{$frames{$issue}}),scalar(@{$proposals{$issue}}),$targets,$prior),"\n";
    }
}
close $out or die $!;
