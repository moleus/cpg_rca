use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows);
use GithubLinks qw(history);

my ($cache,@keys)=@ARGV;
die 'usage: github_links59.pl MIRRORS [PREFIX ...]' unless defined $cache;
my %need=map {$_=>1} @keys;
my @names=qw(commits single mentions ambiguous excluded unique repeated);
local $ENV{GIT_NO_LAZY_FETCH}=1;
local $ENV{GIT_NO_REPLACE_OBJECTS}=1;
print "issue,repo,parent,fix,committed\n";
print STDERR join(',',qw(prefix repo),@names),"\n";
for my $p (rows('results/github59.csv')) {
    my ($k,$repo,$alias,$pin)=@$p{qw(prefix repo alias revision)};
    next if @keys && !delete $need{$k};
    die $k unless $repo=~/^[a-z0-9-]+$/ && $pin=~/^[0-9a-f]{40}$/;
    my $d="$cache/$repo.git";
    die "$k history" if -s "$d/info/grafts" || -s "$d/shallow";
    open my $h,'-|','git','-C',$d,'log','--no-use-mailmap','--no-notes','--no-decorate',
        '--no-show-signature','--format=%H%x09%P%x09%ct%x09%B','-z',$pin,'--' or die $!;
    my ($selected,$stats)=history($h,$repo,$alias,$pin);
    close $h or die "$k log";
    print STDERR join(',',$k,$repo,@$stats{@names}),"\n";
    for my $n (sort {$a<=>$b} keys %$selected) {
        print join(',',"$k-$n",$repo,@{$selected->{$n}}),"\n";
    }
}
die 'unknown prefix' if keys %need;
