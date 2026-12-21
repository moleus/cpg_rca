use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows);
use JSON::PP qw(decode_json);
use Digest::SHA qw(sha1_hex);

my $root=shift or die "expected OODT bare repository and OODT issue pages";
die "expected issue pages" unless @ARGV;
$ENV{GIT_NO_LAZY_FETCH}=1;
my $base='496915f43ce717c218ecccbe904bae8c07d52964';
my $fix='e574ac08cba9d976ea1bffdf51d9b1e683e5750b';
my $pkg='metadata/src/main/java/org/apache/oodt/cas/metadata';
my $ext="$pkg/extractors";
my $reader="$ext/ExternConfigReader.java";
my $log="$ext/ExternMetExtractor.java";
sub git {
    open my $h,'-|','git','-C',$root,@_ or die $!;
    local $/;
    my $text=<$h>;
    close $h or die "@_ failed";
    return $text;
}
sub source {
    my ($rev,$path,$sha,%anchors)=@_;
    my $raw=git('cat-file','blob',"$rev:$path");
    die "$path checksum" unless sha1_hex("blob ".length($raw)."\0".$raw) eq $sha;
    my @lines=split /\n/,$raw;
    for my $i (sort {$a<=>$b} keys %anchors) {
        die "$path $i" if index($lines[$i-1],$anchors{$i})<0;
    }
    return \@lines;
}
die "parent" unless git('rev-parse',"$fix^") eq "$base\n";
source($base,$reader,'7d05bcd886624072e57283440e532d76343fea9e',
    58=>'new ExternalMetExtractorConfig()',61=>'setWorkingDirPath(',69=>'String binPath =',
    72=>'replaceEnvVariables(binPath)',79=>'binPath = binPath.replaceAll(',81=>'config.setExtractorBinPath(binPath)',127=>'return config;');
source($fix,$reader,'c7707632ee1c30fd4412826efb550e284ea9c196',79=>'replaceAll("^\\\\s+", "").replaceAll("\\\\s+$", "")');
source($base,"$ext/ExternalMetExtractorConfig.java",'91d34198f701120750c676d7498b30bdd8a42de8',
    38=>'private String extractorBinPath;',74=>'getExtractorBinPath()',75=>'return extractorBinPath;',
    82=>'setExtractorBinPath(String extractorBinPath)',83=>'this.extractorBinPath = extractorBinPath;');
source($base,"$ext/CmdLineMetExtractor.java",'93ef68bf4cad48935b9cf2ecedbcd2e96fed812b',
    51=>'super(reader)',55=>'CmdLineMetExtractor extractor)',68=>'extractor.extractMetadata(',69=>'configFilePath);');
source($base,"$pkg/AbstractMetExtractor.java",'05a9b522fd94a44b8bef650943f226229f68e113',
    42=>'protected MetExtractorConfig config;',50=>'this.reader = reader;',73=>'return this.extrMetadata(',
    109=>'this.setConfigFile(configFile)',110=>'this.extractMetadata(f)',121=>'extractMetadata(f, new File(configFilePath))',
    155=>'this.setConfigFile(this.reader.parseConfigFile(',169=>'this.config = config;');
my $src=source($base,$log,'095f3d20fa2352ed5dd279c7c1356d2f09fcddb2',
    53=>'new ExternConfigReader()',56=>'super(reader)',80=>'List commandLineList = new Vector()',
    81=>'commandLineList.add(((ExternalMetExtractorConfig) this.config)',82=>'.getExtractorBinPath()',
    88=>'String[] commandLineArgs',89=>'i < commandLineList.size()',90=>'commandLineArgs[i] = StringUtils.replace(',
    91=>'commandLineList.get(i)',100=>'LOG.log(Level.INFO,',101=>'printCommandLine(commandLineArgs)',
    104=>'callProgram(commandLineArgs, workingDir)',105=>'catch (IOException e)',106=>'LOG.log(Level.WARNING,',
    108=>'printCommandLine(commandLineArgs)',135=>'processMain(args, new ExternMetExtractor())');
source($base,'commons/src/main/java/org/apache/oodt/commons/exec/ExecUtils.java','b05d9dead2ac4ce8d8974f7f263b042a5a52e371',
    45=>'printCommandLine(String[] args)',46=>'StringBuffer cmdLine',49=>'i < args.length',50=>'cmdLine.append(args[i])',55=>'return cmdLine.toString()');
my @d;
for my $file (@ARGV) {
    open my $h,'<:raw',$file or die "$file $!";
    local $/;
    push @d,map {$_->{fields}{description}} grep {$_->{key} eq 'OODT-7'} @{decode_json(<$h>)->{issues}};
    close $h or die $!;
}
die "issue" unless @d==1;
my ($info)=$src->[99]=~/"([^"]+)"/;
my ($warning)=$src->[106]=~/"([^"]+)"/;
die "observation" if !$info || !$warning || index($d[0],$info)>=0 ||
    (()=$d[0]=~/WARNING:\s+\Q$warning\E/g)!=1;
my %seen;
for my $r (rows('whole/results/fifteenth-contacts/oodt.csv')) {
    my $k=join '/',@$r{qw(view mode node)};
    die $k if $seen{$k}++ || $r->{issue} ne 'OODT-7' || $r->{root}!=82544
        || $r->{points}!~/ 82544\@\Q$log\E:100\/call\/log$/ || $r->{changed};
    die "selection $k" if $r->{chosen}!=($r->{node}==82230)
        || ($r->{chosen} ? $r->{steps}!=15 || $r->{line}!=61 || $r->{points}!~/instance\/workingDirPath /
                         : $r->{pair_details} ne '82268>82230 outside_arguments 61-62');
}
for my $v (qw(all prior)) {
    for my $m (qw(receiver values)) {
        delete $seen{"$v/$m/$_"} or die "missing $v $m $_" for qw(82230 82252 82257 82259 82268);
    }
}
die "unknown route" if keys %seen;
print "6 parent blobs, 1 fix, 1 WARNING, 0 INFO templates in report, 20 saved routes to INFO, 0 to WARNING\n";
